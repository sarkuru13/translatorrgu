"""Leave one English key and its target duplicates out of retrieval and counts."""

from .corpus import candidates
from .dataset_loader import load_word_dictionary
from .english_galo import ALIASES, EnglishGalo, key, split
from .patterns import PatternModel, expanded, frame_tokens, shape
from .phrasebook import phrases


def evaluate():
    rows = phrases() + candidates()
    engine = EnglishGalo(load_word_dictionary(), rows)
    rewrites = {}
    for row in rows:
        query = expanded(row["english"])
        if (
            key(query) not in engine.exact
            and key(query) not in ALIASES
            and "..." not in query
            and len(split(query)) == 1
        ):
            rewrites.setdefault(query, set()).add(row["galo"])
    recovered = sum(engine.translate(q)["galo"] in targets for q, targets in rewrites.items())
    print(f"{recovered}/{len(rewrites)} expanded contractions retrieved a stored translation")
    keys = [(key(expanded(r["english"])), key(r["galo"]), r) for r in rows]
    eligible = matched = attempted = 0
    for row in candidates():
        text = row["english"]
        if not shape(text):
            continue
        eligible += 1
        words = frame_tokens(text)
        if not any(engine.patterns.compose(text)) and not any(
            1 <= sum(a != b for a, b in zip(words, en)) <= 2
            for en, _, _ in engine.patterns.frames[shape(text)]
        ):
            continue
        query = key(expanded(text))
        refs = {ga for en, ga, _ in keys if en == query}
        training = [r for en, ga, r in keys if en != query and ga not in refs]
        prediction = PatternModel(training, engine.lookup).propose(text)
        if prediction:
            attempted += 1
            hit = key(prediction["text"]) in refs
            matched += hit
            print("match" if hit else "different", ascii(text), ascii(prediction["text"]))
    print(
        f"{len(candidates())} total, {eligible} eligible, {attempted} drafts, {matched} normalized matches"
    )


if __name__ == "__main__":
    evaluate()
