"""Galo-only data preparation. Candidate rows never grant themselves approval."""

import csv
import re
from io import StringIO

from .dataset_loader import DEFAULT_DATA_DIR, load_source_entries

EXAMPLES = DEFAULT_DATA_DIR / "staging" / "examples.csv"


def read_pairs(data, origin, english="english", galo="galo"):
    reader = csv.DictReader(StringIO(data.decode("utf-8-sig")))
    if not origin.strip() or re.search(r"adi[\W_]*galo", origin, re.I):
        raise ValueError("Specify a Galo-only source and reuse terms.")
    if english == galo or not {english, galo}.issubset(reader.fieldnames or []):
        raise ValueError("Select separate English and Galo columns.")
    seen = set()
    for n, row in enumerate(reader, 2):
        en, ga = (str(row.get(k) or "").strip() for k in (english, galo))
        if not en or not ga or None in row or max(len(en), len(ga)) > 3000:
            raise ValueError(f"Check empty, oversized or malformed row {n}.")
        if (en, ga) not in seen:
            seen.add((en, ga))
            yield dict(english=en, galo=ga, origin=f"{origin} · row {n}", unmatched=0)


def extract():
    seen = set()
    for row in load_source_entries():
        # Do not consume the preceding quotation. It may end the previous example.
        for m in re.finditer(
            r"(?<=[.!?])(?=’?\s+([^.!?‘’]{3,150}[.!?])’?\s+‘((?:[^‘’]|’(?=\w)){3,180}[.!?])’)",
            row["entry_text"],
        ):
            ga, en = (s.strip() for s in m.groups())
            if not 2 <= len(ga.split()) <= 24 or not re.fullmatch(r"[A-Za-z\x60 ,'-]+[.!?]", ga):
                continue
            if not re.search(r"[a-z]", ga) or len(en.split()) < 2 or (en, ga) in seen:
                continue
            seen.add((en, ga))
            yield dict(
                english=en,
                galo=ga,
                origin="Galo dictionary PDF p. " + row["source_pdf_page"],
                reviewed=0,
                unmatched=0,
            )


def candidates():
    if not EXAMPLES.exists():
        return []
    with EXAMPLES.open(encoding="utf8", newline="") as f:
        return [dict(r, reviewed=0, unmatched=0) for r in csv.DictReader(f)]


if __name__ == "__main__":
    rows = list(extract())
    with EXAMPLES.open("w", encoding="utf8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows), "unreviewed examples")
