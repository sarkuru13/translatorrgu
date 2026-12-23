"""Local language profiles. Each profile owns its mappings and correction store."""

import csv
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from . import reviews
from .dataset_loader import DEFAULT_DATA_DIR, load_word_dictionary
from .preprocessing import normalize_word
from .reviews import records


@dataclass(frozen=True)
class Profile:
    name: str
    folder: Path
    database: Path
    builtin: bool = False

    def revision(self):
        files = (
            ("dictionary_candidates.csv", "examples.csv", "phrasebook.csv", "galo_samples.html")
            if self.builtin
            else ("dictionary.csv", "sentences.csv")
        )
        return tuple(
            p.stat().st_mtime_ns if p.exists() else None
            for p in [*(self.folder / f for f in files), self.database]
        )

    def engine(self):
        approved = records(self.database, True)
        if self.builtin:
            from .corpus import candidates
            from .english_galo import EnglishGalo
            from .phrasebook import phrases

            corpus = phrases() + candidates()
            return EnglishGalo(load_word_dictionary(), approved + corpus, LocalIndex(corpus))
        words = read_csv(self.folder / "dictionary.csv")
        sentences = read_csv(self.folder / "sentences.csv")
        return MappedEngine(words, sentences, approved)


def available():
    base = Profile("Galo", DEFAULT_DATA_DIR / "staging", reviews.REVIEWS_DB, True)
    root = DEFAULT_DATA_DIR / "languages"
    profiles = [base]
    if root.is_dir():
        for folder in sorted(root.iterdir()):
            if (
                folder.is_dir()
                and not folder.is_symlink()
                and folder.name.casefold() != "galo"
                and not folder.name.startswith(".")
                and any((folder / f).is_file() for f in ("dictionary.csv", "sentences.csv"))
            ):
                profiles.append(Profile(folder.name, folder, folder / "reviews.sqlite"))
    return profiles


class LocalIndex:
    """Load vectors on demand. Exact and grammar matches work without Ollama."""

    def __init__(self, rows):
        self.rows = rows
        self.index = None

    def search(self, text, limit):
        if not self.rows:
            return []
        if self.index is None:
            from .semantic import Index

            self.index = Index(self.rows, "english")
        return self.index.search(text, limit)


def read_csv(path):
    if not path.is_file():
        raise ValueError(f"Missing {path.name} in the {path.parent.name} profile.")
    rows = []
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, strict=True)
        if not {"english", "target"}.issubset(reader.fieldnames or []):
            raise ValueError(f"{path.name} requires english and target columns.")
        for item in reader:
            en, target = ((item.get(field) or "").strip() for field in ("english", "target"))
            if not en or not target or None in item:
                raise ValueError(f"Invalid mapping in {path.name} at line {reader.line_num}.")
            rows.append(
                dict(
                    english=en,
                    target=target,
                    origin=item.get("source") or path.name,
                    pos=(item.get("part_of_speech") or "").strip(),
                )
            )
    return rows


def key(text):
    return normalize_word(text).rstrip(".!?").strip()


class MappedEngine:
    """Exact lookup and one aligned replacement. No Galo prompts or suffixes."""

    def __init__(self, words, sentences, approved):
        self.words = defaultdict(list)
        self.exact = defaultdict(list)
        self.frames = defaultdict(list)
        for row in words:
            self.words[key(row["english"])].append(row)
        corrections = [
            dict(english=r["english"], target=r["galo"], origin=r["origin"], reviewed=True)
            for r in sorted(approved, key=lambda r: r["id"], reverse=True)
        ]
        for row in corrections + sentences:
            en = key(row["english"])
            self.exact[en].append(row)
            self.frames[len(en.split())].append(row)

    def translate(self, text):
        def result(target, method, examples):
            return dict(
                english=text, target=target, method=method, examples=examples, note="", gloss={}
            )

        en = key(text)
        hits = self.exact.get(en) or self.words.get(en)
        if hits:
            return result(
                hits[0]["target"], "Reviewed" if hits[0].get("reviewed") else "Source match", hits
            )
        query = en.split()
        candidates = {}
        if len(query) >= 3:
            for row in self.frames[len(query)]:
                if row["english"].endswith("?") != text.endswith("?"):
                    continue
                other = key(row["english"]).split()
                changes = [(a, b) for a, b in zip(other, query) if a != b]
                if len(changes) != 1:
                    continue
                before, after = changes[0]
                if other.count(before) != 1:
                    continue
                for old in self.words.get(before, ()):
                    pattern = re.compile(r"(?<!\w)" + re.escape(old["target"]) + r"(?!\w)")
                    for new in self.words.get(after, ()):
                        if not old["pos"] or old["pos"] != new["pos"]:
                            continue
                        output, n = pattern.subn(lambda _: new["target"], row["target"])
                        if n == 1:
                            candidates[output] = [row, old, new]
        if len(candidates) == 1:
            output, examples = next(iter(candidates.items()))
            return result(output, "Example-based draft", examples)
        examples = [r for w in query for r in self.words.get(w, ())]
        return result("", "Needs review", examples[:8])
