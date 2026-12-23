"""Extract candidate Galo headwords and raw entry text for human review.

This is an import aid, not an automatic translator-dictionary builder. It uses
font size and position in the PDF to locate entry starts, reconstructs the two
columns in reading order, and keeps the source page for every candidate. Review
the output against the original PDF before converting any entry into an app
mapping. Requires pdfplumber (kept out of the app's runtime requirements).
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
from typing import Any

import pdfplumber

TITLE = "Galo-English Dictionary with English-Galo Index"
COPYRIGHT = "© 2009 Galo Language Development Committee; published by Galo Welfare Society"
DEFAULT_START_PAGE = 24  # PDF page; printed page 1
DEFAULT_END_PAGE = 349  # PDF page; printed page 326
COLUMN_SPLIT_X = 300


def is_entry_start(word: dict[str, Any]) -> bool:
    """Identify the PDF's bold 12-point lexical headword markers."""
    return "Bold" in str(word.get("fontname", "")) and 11.5 <= float(word.get("size", 0)) <= 12.5


def reading_order(words: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Group words into visual lines, then read each line left to right."""
    by_y = sorted(words, key=lambda word: (word["top"], word["x0"]))
    lines: list[list[dict[str, Any]]] = []
    line_top = -100.0
    for word in by_y:
        if not lines or word["top"] - line_top > 2.5:
            lines.append([word])
            line_top = word["top"]
        else:
            lines[-1].append(word)
    return [word for line in lines for word in sorted(line, key=lambda item: item["x0"])]


def extract_entries(pdf_path: Path, start_page: int, end_page: int) -> list[dict[str, Any]]:
    """Reconstruct the Galo-English dictionary entries in reading order."""
    entries: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    current_words: list[str] = []

    def save_current() -> None:
        nonlocal current, current_words
        if current is not None:
            current["entry_text"] = " ".join(current_words).strip()
            entries.append(current)
        current = None
        current_words = []

    with pdfplumber.open(pdf_path) as pdf:
        if start_page < 1 or end_page > len(pdf.pages) or start_page > end_page:
            raise ValueError(f"Choose PDF pages between 1 and {len(pdf.pages)} with start <= end.")
        for page_number in range(start_page, end_page + 1):
            page = pdf.pages[page_number - 1]
            words = page.extract_words(extra_attrs=["fontname", "size"])
            # The dictionary uses two vertical columns. Read each column down,
            # left column first, so entries that cross a column/page break join
            # the preceding headword until the next bold headword marker.
            columns = [
                reading_order([w for w in words if w["x0"] < COLUMN_SPLIT_X]),
                reading_order([w for w in words if w["x0"] >= COLUMN_SPLIT_X]),
            ]
            for column in columns:
                for word in column:
                    # Running heads and folios are above/below the body text.
                    if word["top"] < 85 or word["top"] > 810:
                        continue
                    if is_entry_start(word):
                        save_current()
                        current = {
                            "galo_headword": word["text"],
                            "source_pdf_page": page_number,
                            "source_printed_page": page_number - 23,
                            "review_status": "needs_human_review",
                        }
                        current_words = [word["text"]]
                    elif current is not None:
                        current_words.append(word["text"])
        save_current()
    return entries


def extract_english_index_lines(
    pdf_path: Path, start_page: int = 350, end_page: int = 467
) -> list[dict[str, Any]]:
    """Extract reviewable English→Galo candidates from index typography."""
    rows: list[dict[str, Any]] = []
    with pdfplumber.open(pdf_path) as pdf:
        if start_page < 1 or end_page > len(pdf.pages) or start_page > end_page:
            raise ValueError(f"Choose PDF pages between 1 and {len(pdf.pages)} with start <= end.")
        for page_number in range(start_page, end_page + 1):
            page = pdf.pages[page_number - 1]
            words = page.extract_words(extra_attrs=["fontname", "size"])
            for column_name, column_words in (
                ("left", [w for w in words if w["x0"] < COLUMN_SPLIT_X]),
                ("right", [w for w in words if w["x0"] >= COLUMN_SPLIT_X]),
            ):
                lines: list[list[dict[str, Any]]] = []
                line_top = -100.0
                for word in sorted(column_words, key=lambda w: (w["top"], w["x0"])):
                    if word["top"] < 85 or word["top"] > 790:
                        continue
                    if not lines or word["top"] - line_top > 3.0:
                        lines.append([word])
                        line_top = word["top"]
                    else:
                        lines[-1].append(word)
                current_english = ""
                current_complete = True
                for line_number, line in enumerate(lines, start=1):
                    raw_line = " ".join(
                        w["text"] for w in sorted(line, key=lambda w: w["x0"])
                    ).strip()
                    if not raw_line:
                        continue
                    regular = [
                        w["text"]
                        for w in sorted(line, key=lambda w: w["x0"])
                        if "Bold" not in str(w.get("fontname", ""))
                        and "Italic" not in str(w.get("fontname", ""))
                    ]
                    pos = [
                        w["text"]
                        for w in sorted(line, key=lambda w: w["x0"])
                        if "Italic" in str(w.get("fontname", ""))
                    ]
                    galo = [
                        w["text"]
                        for w in sorted(line, key=lambda w: w["x0"])
                        if "Bold" in str(w.get("fontname", ""))
                        and "Italic" not in str(w.get("fontname", ""))
                        and float(w.get("size", 0)) < 13
                    ]
                    if regular:
                        phrase = " ".join(regular).strip()
                        current_english = (
                            phrase
                            if current_complete or not current_english
                            else f"{current_english} {phrase}"
                        )
                        current_complete = False
                    english_candidate = current_english
                    pos_candidate = " ".join(pos).strip()
                    galo_candidate = " ".join(galo).strip()
                    if pos_candidate and galo_candidate:
                        current_complete = True
                    rows.append(
                        {
                            "english_index_line": raw_line,
                            "english_candidate": english_candidate,
                            "galo_candidate": galo_candidate,
                            "part_of_speech_candidate": pos_candidate,
                            "source_pdf_page": page_number,
                            "source_printed_page": page_number - 23,
                            "column": column_name,
                            "line_number_in_column": line_number,
                            "review_status": "needs_human_review",
                        }
                    )
    return rows


def write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path, help="Path to the source dictionary PDF")
    parser.add_argument("--output", type=Path, required=True, help="Output Galo-English review CSV")
    parser.add_argument(
        "--index-output", type=Path, help="Optional output CSV for the English-Galo index"
    )
    parser.add_argument(
        "--start-page",
        type=int,
        default=DEFAULT_START_PAGE,
        help="First physical PDF page (default: 24)",
    )
    parser.add_argument(
        "--end-page",
        type=int,
        default=DEFAULT_END_PAGE,
        help="Last physical PDF page (default: 349)",
    )
    args = parser.parse_args()

    entries = extract_entries(args.pdf, args.start_page, args.end_page)
    write_csv(
        args.output,
        entries,
        ["galo_headword", "entry_text", "source_pdf_page", "source_printed_page", "review_status"],
    )
    print(f"Extracted {len(entries)} candidate Galo-English entries to {args.output}")
    if args.index_output:
        index_rows = extract_english_index_lines(args.pdf)
        write_csv(
            args.index_output,
            index_rows,
            [
                "english_index_line",
                "english_candidate",
                "galo_candidate",
                "part_of_speech_candidate",
                "source_pdf_page",
                "source_printed_page",
                "column",
                "line_number_in_column",
                "review_status",
            ],
        )
        print(f"Extracted {len(index_rows)} English-Galo index lines to {args.index_output}")
        candidate_rows = [
            {
                "galo": row["galo_candidate"],
                "english": row["english_candidate"],
                "part_of_speech": row["part_of_speech_candidate"],
                "source_pdf_page": row["source_pdf_page"],
                "source_printed_page": row["source_printed_page"],
                "source_line": row["english_index_line"],
                "review_status": "needs_human_review",
            }
            for row in index_rows
            if row["english_candidate"] and row["galo_candidate"]
        ]
        candidate_path = args.index_output.parent / "dictionary_candidates.csv"
        write_csv(
            candidate_path,
            candidate_rows,
            [
                "galo",
                "english",
                "part_of_speech",
                "source_pdf_page",
                "source_printed_page",
                "source_line",
                "review_status",
            ],
        )
        print(f"Prepared {len(candidate_rows)} word-translation candidates at {candidate_path}")


if __name__ == "__main__":
    main()
