"""Load and validate the editable CSV translation datasets."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def load_word_dictionary(path: str | Path | None = None) -> list[dict[str, Any]]:
    """Load extracted English–Galo index candidates with source provenance."""
    file_path = Path(path) if path else DEFAULT_DATA_DIR / "staging" / "dictionary_candidates.csv"
    try:
        with file_path.open(encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            required = {"galo", "english"}
            if not reader.fieldnames or not required.issubset(reader.fieldnames):
                raise ValueError("Word dictionary CSV must have columns: galo, english.")
            rows = []
            for index, item in enumerate(reader, start=1):
                galo = (item.get("galo") or "").strip()
                english = (item.get("english") or "").strip()
                if galo and english:
                    rows.append(
                        {
                            "galo": galo,
                            "english": english,
                            "part_of_speech": (item.get("part_of_speech") or "").strip(),
                            "source_pdf_page": (item.get("source_pdf_page") or "").strip(),
                            "source_printed_page": (item.get("source_printed_page") or "").strip(),
                            "review_status": (
                                item.get("review_status") or "needs_human_review"
                            ).strip(),
                            "row": index,
                        }
                    )
            return rows
    except FileNotFoundError as exc:
        raise ValueError(
            f"Extracted dictionary candidates not found: {file_path}. "
            "Run scripts/extract_dictionary_pdf.py with the source dictionary PDF."
        ) from exc
    except (csv.Error, OSError) as exc:
        raise ValueError(f"Could not read word dictionary: {exc}") from exc


def load_sentence_dictionary(path: str | Path | None = None) -> list[dict[str, str]]:
    """Load sentence pairs and their provenance/verification metadata."""
    file_path = Path(path) if path else DEFAULT_DATA_DIR / "sentence_dictionary.csv"
    try:
        with file_path.open(encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            required = {"galo_sentence", "english_sentence", "source", "verified"}
            if not reader.fieldnames or not required.issubset(reader.fieldnames):
                raise ValueError(
                    "Sentence CSV must have columns: galo_sentence, english_sentence, source, verified."
                )
            rows = []
            for item in reader:
                if (
                    item.get("galo_sentence", "").strip()
                    and item.get("english_sentence", "").strip()
                ):
                    rows.append({key: (item.get(key) or "").strip() for key in required})
            return rows
    except FileNotFoundError as exc:
        raise ValueError(f"Sentence dataset not found: {file_path}") from exc
    except (csv.Error, OSError) as exc:
        raise ValueError(f"Could not read sentence dataset: {exc}") from exc


def load_source_entries(path: str | Path | None = None) -> list[dict[str, str]]:
    """Load reconstructed Galo–English entries for source review in the app."""
    file_path = Path(path) if path else DEFAULT_DATA_DIR / "staging" / "galo_english_entries.csv"
    try:
        with file_path.open(encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            required = {
                "galo_headword",
                "entry_text",
                "source_pdf_page",
                "source_printed_page",
                "review_status",
            }
            if not reader.fieldnames or not required.issubset(reader.fieldnames):
                raise ValueError("Source entries CSV is missing required review columns.")
            return [{key: (row.get(key) or "").strip() for key in required} for row in reader]
    except FileNotFoundError as exc:
        raise ValueError(f"Source entry CSV not found: {file_path}") from exc
    except (csv.Error, OSError) as exc:
        raise ValueError(f"Could not read source entry CSV: {exc}") from exc
