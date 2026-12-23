"""Restore educational material locally on a new installation."""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from src.dataset_loader import DEFAULT_DATA_DIR, load_word_dictionary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--pdf", type=Path, help="Authorized 2009 dictionary PDF (original pagination)"
    )
    parser.add_argument(
        "--phrases",
        action="store_true",
        help="Fetch educational-use pages from Omniglot with attribution",
    )
    parser.add_argument(
        "--samples",
        action="store_true",
        help="Add Galo sample sentences to an existing installation",
    )
    args = parser.parse_args()
    repo = Path(__file__).resolve().parent
    folder = DEFAULT_DATA_DIR / "staging"
    folder.mkdir(parents=True, exist_ok=True)

    def run(*cmd):
        subprocess.run([sys.executable, *cmd], cwd=repo, check=True)

    if args.pdf:
        if not args.pdf.is_file():
            parser.error("Check the dictionary PDF path.")
        if any(
            (folder / name).exists()
            for name in (
                "dictionary_candidates.csv",
                "galo_english_entries.csv",
                "english_galo_index.csv",
                "examples.csv",
            )
        ):
            parser.error(
                "Use a fresh folder or move existing dictionary files to a backup before rebuilding."
            )
        run(
            "scripts/extract_dictionary_pdf.py",
            args.pdf.resolve(),
            "--output",
            folder / "galo_english_entries.csv",
            "--index-output",
            folder / "english_galo_index.csv",
        )
        run("-m", "src.corpus")
    if args.phrases:
        if (folder / "phrasebook.csv").exists():
            parser.error("Back up and move the existing phrasebook.csv before rebuilding.")
        for name in ("phrases", "numbers"):
            page = folder / (name + ".html")
            if not page.exists():
                shell = shutil.which("pwsh") or shutil.which("powershell")
                if not shell:
                    parser.error(
                        "Save the two Omniglot pages as phrases.html and numbers.html in data/staging."
                    )
                run_ps = f"Invoke-WebRequest -UseBasicParsing -Uri 'https://omniglot.com/language/{name}/galo.htm' -OutFile '{name}.html' -ErrorAction Stop"
                subprocess.run([shell, "-NoProfile", "-Command", run_ps], cwd=folder, check=True)
            data = page.read_bytes()
            if b"galo" not in data.lower() or b"<td" not in data.lower():
                parser.error("Source page changed. Inspect the source before proceeding.")
        run("-m", "src.phrasebook")
    if args.phrases or args.samples:
        from src.phrasebook import samples

        page = folder / "galo_samples.html"
        if not page.exists():
            from urllib.request import urlopen

            with urlopen("https://www.omniglot.com/writing/galo.htm", timeout=30) as response:
                section = response.read().decode("utf-8-sig").partition("Sample sentences</h2>")[2]
            section = section.partition("</ul>")[0]
            if "<li>" not in section:
                parser.error("Check the Galo sample sentences section on Omniglot.")
            page.write_text(section + "</ul>", encoding="utf8")
        if not samples():
            parser.error("No sample sentences parsed. Check galo_samples.html.")
    from src.corpus import candidates
    from src.phrasebook import phrases

    words = load_word_dictionary()
    if not words:
        parser.error("Dictionary is empty. Check the original PDF edition.")
    print("Dictionary:", len(words), "Examples:", len(candidates()), "Phrasebook:", len(phrases()))


if __name__ == "__main__":
    main()
