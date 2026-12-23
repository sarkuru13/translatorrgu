"""Evidence-preserving analysis. Never equate spelling systems automatically."""

import re
from collections import Counter

from .preprocessing import normalize_word

SUBJECT = {"i": "i", "you": "you (sg.)", "he": "he/she", "she": "he/she"}
OBJECT = {"me": "me (obj.)", "you": "you (sg. obj.)", "him": "him/her", "her": "him/her"}


def source(row):
    return dict(
        english=row["english"],
        galo=row["galo"],
        origin="Dictionary PDF p. " + str(row.get("source_pdf_page", "")),
    )


def adapt(key, words, exact):
    """Adapt only explicit, attested singular pronoun frames from the dictionary."""
    pair = re.fullmatch(r"(i|you|he|she) (like|love)(s?) (me|you|him|her)", key)
    past = re.fullmatch(r"(you|he|she) ([a-z]+ed the [a-z]+)", key)
    if pair:
        sub, verb, suffix, obj = pair.groups()
        if bool(suffix) != (sub in ("he", "she")) or (sub, obj) in {
            ("i", "me"),
            ("you", "you"),
            ("he", "him"),
            ("she", "her"),
        }:
            return
        template = "i like him" if verb == "like" else "i love you"
        original = r"qo (?:`mwvm|`bwvm) (.+)" if verb == "like" else r"qo `nom (.+)"
        keys = [SUBJECT[sub], OBJECT[obj]]
    elif past:
        sub, rest = past.groups()
        template = "i " + rest
        original = r"qo (\S+ `vm \S+\.)"
        keys = [SUBJECT[sub]]
    else:
        return
    if not all(words.get(k) for k in keys):
        return
    for row in exact.get(template, []):
        if not row["origin"].startswith("Galo dictionary PDF"):
            continue
        match = re.fullmatch(original, row["galo"])
        if match:
            entries = [words[k][0] for k in keys]
            output = " ".join([e["galo"] for e in entries] + [match[1]])
            return output, [row] + [source(e) for e in entries]


def profile(rows):
    """Count observable forms only. Sentence-initial words are not parse labels."""
    groups = {
        "I at start": r"^i\b",
        "You at start": r"^you\b",
        "This at start": r"^this\b",
        "That at start": r"^that\b",
        "You at end": r"\byou[.!?]*$",
        "Negative wording": r"\b(?:not|never|no)\b|n['’]t\b",
        "Question mark": r"\?$",
        "Past verb + the + noun": r"^i [a-z]+ed the [a-z]+[.!]?$",
    }
    output = []
    for name, pattern in groups.items():
        group = [r for r in rows if re.search(pattern, normalize_word(r["english"]))]
        pairs = [normalize_word(r["galo"]).strip(" .!?").split() for r in group]

        def frequent(pos):
            counts = Counter(p[pos] for p in pairs if p)
            return ", ".join(f"{token} ({n})" for token, n in counts.most_common(4))

        output.append(
            {
                "English pattern": name,
                "Pairs": len(group),
                "First Galo forms": frequent(0),
                "Last Galo forms": frequent(-1),
            }
        )
    return output
