"""Pretrain on lexical candidates, fine-tune on pairs, then optionally run REINFORCE."""

import argparse
import json
import random
from difflib import SequenceMatcher

from .corpus import candidates
from .dataset_loader import DEFAULT_DATA_DIR, load_word_dictionary
from .learning import EN, GA, ROOT, Network, normalize_word, torch
from .workbench import records


def expand(rows):
    return [(d, a, b) for e, g in rows for d, a, b in ((GA, e, g), (EN, g, e))]


def reward(pred, gold):
    return SequenceMatcher(None, pred, normalize_word(gold), autojunk=False).ratio()


def policy_loss(net, pairs):
    x, y = net.batch(pairs)
    with torch.no_grad():
        greedy, _ = net.generate(x, limit=72)
    sampled, logp = net.generate(x, sample=True, limit=72)
    advantage = torch.tensor(
        [reward(s, b) - reward(g, b) for s, g, (_, _, b) in zip(sampled, greedy, pairs)]
    )
    return -(advantage * logp).mean() + 0.25 * net.loss(x, y)


@torch.no_grad()
def evaluate(net, test):
    metrics = {}
    for direction, name in [(EN, "to_english"), (GA, "to_galo")]:
        pairs = [p for p in test if p[0] == direction]
        predictions = net.generate(net.batch(pairs)[0])[0]
        metrics[name] = round(
            sum(reward(s, b) for s, (_, _, b) in zip(predictions, pairs)) / len(pairs), 4
        )
    return metrics


def run(weak=False, epochs=10, steps=24):
    random.seed(42)
    torch.manual_seed(42)
    torch.set_num_threads(3)
    rows = candidates() if weak else records(DEFAULT_DATA_DIR / "reviews.sqlite", True)
    pairs = sorted(
        {
            (normalize_word(r["english"]), normalize_word(r["galo"]))
            for r in rows
            if max(len(r["english"]), len(r["galo"])) <= 100
        }
    )
    if len(pairs) < 10:
        raise ValueError(
            "At least 10 distinct pairs of up to 100 characters are needed for this split."
        )
    random.shuffle(pairs)
    cut = max(1, len(pairs) // 10)
    hold = pairs[:cut]
    blocked = [{p[i] for p in hold} for i in (0, 1)]

    def allowed(p):
        return p[0] not in blocked[0] and p[1] not in blocked[1]

    train = expand([p for p in pairs[cut:] if allowed(p)])
    if not train:
        raise ValueError("No independent training pairs remain.")
    words = expand(
        [
            (e, g)
            for r in load_word_dictionary()
            for e, g in [(normalize_word(r["english"]), normalize_word(r["galo"]))]
            if allowed((e, g)) and max(len(e), len(g)) <= 40
        ]
    )
    chars = "".join(sorted(set("".join(a + b for _, a, b in words + train))))
    net = Network(chars)
    folder = ROOT / ("experimental" if weak else "approved")
    folder.mkdir(parents=True, exist_ok=True)
    stats = dict(
        training_pairs=len(train) // 2,
        held_out=len(hold),
        weak=weak,
        seed=42,
        epochs=epochs,
        policy_steps=steps,
        metric="mean character SequenceMatcher ratio",
    )

    def checkpoint(stage):
        stats[stage] = evaluate(net, expand(hold))
        tmp = folder / (stage + ".tmp")
        torch.save(dict(chars=chars, weights=net.state_dict()), tmp)
        tmp.replace(folder / (stage + ".pt"))
        (folder / "metrics.json").write_text(json.dumps(stats, indent=2))
        print(stage, stats[stage], flush=True)

    for stage, data, count in [("base", words, 2), ("tuned", train, epochs)]:
        opt = torch.optim.Adam(net.parameters(), lr=0.003)
        for epoch in range(count):
            random.shuffle(data)
            for i in range(0, len(data), 64):
                opt.zero_grad()
                loss = net.loss(*net.batch(data[i : i + 64]))
                loss.backward()
                torch.nn.utils.clip_grad_norm_(net.parameters(), 1)
                opt.step()
            print(stage, epoch + 1, round(loss.item(), 4), flush=True)
        checkpoint(stage)
    if steps:
        opt = torch.optim.Adam(net.parameters(), lr=0.0001)
        for _ in range(steps):
            opt.zero_grad()
            loss = policy_loss(net, random.choices(train, k=12))
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 1)
            opt.step()
        checkpoint("policy")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--weak", action="store_true")
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--steps", type=int, default=24)
    args = parser.parse_args()
    if args.epochs < 1 or args.steps < 0:
        parser.error("Use positive epochs and nonnegative policy steps.")
    run(**vars(args))
