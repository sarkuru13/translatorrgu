"""Bounded search for editable drafts when whole sentence transfer fails."""

import re
from math import log

from .patterns import expanded, question
from .preprocessing import normalize_word


def suggest(engine, text, verbs):
    words = re.findall(r"[\w]+(?:'[\w]+)*", expanded(text))
    if len(words) < 2 or len(set(words)) < 2:
        return None
    model = engine.patterns
    slots = []
    evidence = []
    predicates = []
    anchors = 0
    content = False
    for i, word in enumerate(words):
        if word in {"a", "an", "the"}:
            continue
        if word in {"am", "is", "are"} and any(w.endswith("ing") for w in words):
            continue
        if word in {"do", "does"} and words[i + 1 : i + 2] == ["not"]:
            continue
        choices = {}
        observed = model.progressive(word)
        for form, p, row in observed:
            choices[form] = p
            if row:
                evidence.append(row)
        base = verbs.get(word, word)
        rows = engine.lookup(base)
        if not rows and word.endswith("s"):
            rows = engine.lookup(word[:-1])
        if not rows and word.endswith("ing"):
            rows = engine.lookup(word[:-3]) or engine.lookup(word[:-3] + "e")
        is_verb = observed or any(r.get("part_of_speech", "").startswith("v") for r in rows)
        if is_verb and word not in {
            "am",
            "is",
            "are",
            "was",
            "were",
            "to",
            "of",
            "for",
            "in",
            "on",
            "at",
        }:
            predicates.append(len(slots))
        if not observed and word not in {
            "not",
            "never",
            "cannot",
            "did",
            "was",
            "were",
            "will",
            "would",
            "could",
            "should",
        }:
            for r in rows[:6]:
                form = re.sub(r" \(\d+\)$", "", normalize_word(r["galo"]))
                if (
                    word in verbs
                    and word.endswith("s")
                    and form.endswith("nam")
                    and r.get("part_of_speech", "").startswith("v")
                    and len(model.progressives) >= 3
                ):
                    form = form[:-3] + "duu"
                if re.fullmatch(r"[\w\x60]+(?:[- ][\w\x60]+)*", form):
                    choices.setdefault(form, 1 / (1 + len(choices)))
        if choices:
            anchors += 1
            if word not in {
                "i",
                "you",
                "he",
                "she",
                "we",
                "they",
                "me",
                "him",
                "her",
                "them",
                "us",
                "it",
            }:
                content = True
        elif word.isdigit():
            choices[word] = 1
        else:
            choices["[" + word + "]"] = 1
        slots.append(choices)
    if not content or (anchors == 1 and not predicates):
        return None

    # Keep complex clauses intact. Try final verb order for a simple clause.
    orders = [(slots, 1.0)]
    if (
        len(predicates) == 1
        and predicates[0] < len(slots) - 1
        and not set(words).intersection({"and", "or", "but", "if", "because", "that"})
    ):
        j = predicates[0]
        orders.append((slots[:j] + slots[j + 1 :] + [slots[j]], 2.0))
    ask = question(text)
    candidates = {}
    for order, prior in orders:
        beam = [(log(prior), ())]
        for slot in order:
            next_beam = []
            for score, seq in beam:
                for form, p in slot.items():
                    prev = seq[-1] if seq else "<s>"
                    value = score + log(p)
                    for token in form.split():
                        value += log(
                            (model.transitions[prev, token] + 0.1)
                            / (model.context[prev] + 0.1 * len(model.vocab))
                        )
                        prev = token
                    next_beam.append((value, seq + tuple(form.split())))
            beam = sorted(next_beam, reverse=True)[:12]
        for score, seq in beam:
            if ask and observed_question_marker(model, seq):
                seq += ("\x60ko",)
            candidates[seq] = max(score, candidates.get(seq, float("-inf")))
    best = max(candidates, key=candidates.get)
    ending = "?" if ask else "!" if text.endswith("!") else "."
    return " ".join(best) + ending, evidence[:3]


def observed_question_marker(model, seq):
    return seq[-1].endswith("duu") and model.transitions[seq[-1], "\x60ko"] > 0
