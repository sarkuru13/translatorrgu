"""Plain text, PDF and spreadsheet interchange."""

import csv
import re
from io import BytesIO, StringIO


def segments(data, filename):
    if filename.lower().endswith(".pdf"):
        import pdfplumber
        from pdfplumber.utils.exceptions import PdfminerException

        try:
            with pdfplumber.open(BytesIO(data)) as pdf:
                pages = [page.extract_text() or "" for page in pdf.pages]
        except (PdfminerException, ValueError, OSError) as exc:
            raise ValueError("Cannot read this PDF. Try an unlocked, searchable PDF.") from exc
    else:
        try:
            pages = [data.decode("utf-8-sig")]
        except UnicodeDecodeError as exc:
            raise ValueError("Save the text file as UTF-8 and try again.") from exc
    output, blank = [], []
    for number, page in enumerate(pages, 1):
        if not page.strip():
            blank.append(number)
        for paragraph in re.split(r"\n\s*\n", page):
            for sentence in re.split(r"(?<=[.!?।])\s+", " ".join(paragraph.split())):
                if sentence:
                    output.append((number, sentence))
    return output, blank


def safe_cell(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def bilingual_csv(rows, language):
    stream = StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(["Page", "English", safe_cell(language), "Method", "Notes"])
    for row in rows:
        writer.writerow(
            [safe_cell(row[k]) for k in ("page", "english", "target", "method", "note")]
        )
    return stream.getvalue().encode("utf-8-sig")
