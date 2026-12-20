"""Local review queue, bilingual retrieval and page-preserving draft translation."""
import re
import sqlite3
from contextlib import closing
from io import BytesIO

from .preprocessing import normalize_word, tokenize
from .ollama_client import OllamaError


def connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS pairs (
        id INTEGER PRIMARY KEY, english TEXT NOT NULL, galo TEXT NOT NULL,
        origin TEXT NOT NULL, priority INTEGER NOT NULL, reviewed INTEGER DEFAULT 0,
        UNIQUE(english, galo))""")
    return db


def save(path, rows):
    with closing(connect(path)) as db, db:
        for row in rows:
            en, ga = row["english"].strip(), row["galo"].strip()
            if not en or not ga:
                raise ValueError("Both languages are required.")
            db.execute("""INSERT INTO pairs(english,galo,origin,priority) VALUES(?,?,?,?)
                        ON CONFLICT(english,galo) DO NOTHING""",
                       (en, ga, row["origin"], row["unmatched"]))


def review(path, key, en, ga):
    if not en.strip() or not ga.strip():
        raise ValueError("Both languages are required.")
    with closing(connect(path)) as db, db:
        db.execute("UPDATE pairs SET english=?,galo=?,reviewed=1 WHERE id=?",
                   (en.strip(), ga.strip(), key))


def discard(path, key):
    with closing(connect(path)) as db, db:
        db.execute("DELETE FROM pairs WHERE id=?", (key,))


def records(path, reviewed):
    with closing(connect(path)) as db:
        return [dict(r) for r in db.execute(
            "SELECT * FROM pairs WHERE reviewed=? ORDER BY priority DESC,id", (int(reviewed),))]


def terms(s):
    return {t for t in tokenize(normalize_word(s)) if any(c.isalpha() for c in t)}


def retrieve(text, lang, rows):
    query = terms(text)
    hits = []
    for row in rows:
        if not row["reviewed"]:
            continue
        candidate = terms(row[lang])
        overlap = len(query & candidate)
        exact = normalize_word(text) == normalize_word(row[lang])
        if overlap or exact:
            hits.append((2 if exact else overlap / len(query | candidate), row))
    return [r for _, r in sorted(hits, key=lambda item: -item[0])[:5]]


def translate(engine, rows, text, source, client=None, model="gemma3:1b", origin="Text", index=None):
    if source not in ("english", "galo") or not text.strip():
        raise ValueError("Enter Galo or English text.")
    target = "galo" if source == "english" else "english"
    examples = retrieve(text, source, rows)
    exact = list(dict.fromkeys(r[target] for r in examples
                               if normalize_word(text) == normalize_word(r[source])))
    warning = baseline = ""
    retrieval_error = ""
    if index is not None and not exact:
        try:
            hits = index.search(text)
            known = {(r["english"],r["galo"]) for r in examples}
            examples = examples[:2] + [h for h in hits if (h["english"],h["galo"]) not in known][:3] + examples[2:]
            examples = examples[:5]
        except (OSError, ValueError, KeyError, TypeError) as exc:
            retrieval_error = str(exc)
    if exact:
        result = dict(translated_text=" / ".join(exact), method="Reviewed pair" if len(exact)==1
                      else "Multiple reviewed meanings", unknown_words=[], sources=[])
    else:
        direct = engine.translate_word(text, source, target)
        result = direct if direct["sources"] else engine.predict_translation(text, source, target)
        if client and not direct["sources"] and (result["sources"] or examples):
            baseline = result["translated_text"]
            try:
                context = [dict(english_sentence=r["english"], galo_sentence=r["galo"],
                                verified="true" if r["reviewed"] else "candidate") for r in examples]
                draft = client.suggest_translation(text, source, target, model, engine.word_rows,
                                                    context, result["unknown_words"])
                if terms(draft["translated_text"]) <= terms(text):
                    warning = "AI returned only input words or no usable text."
                else:
                    result = draft
            except OllamaError as exc:
                warning = str(exc)
    return {source:text, target:result["translated_text"], "origin":origin,
            "method":result["method"], "unmatched":len(result["unknown_words"]),
            "unknown":", ".join(result["unknown_words"]), "warning":warning,
            "pages":", ".join(dict.fromkeys(s["PDF page"] for s in result["sources"])),
            "dictionary_draft":baseline, "examples":examples, "retrieval_error":retrieval_error}


def segments(data, filename):
    if filename.lower().endswith(".pdf"):
        import pdfplumber
        with pdfplumber.open(BytesIO(data)) as pdf:
            pages = [page.extract_text() or "" for page in pdf.pages]
    else:
        pages = [data.decode("utf-8-sig")]
    output, blank = [], []
    for number, page in enumerate(pages, 1):
        if not page.strip():
            blank.append(number)
        for paragraph in re.split(r"\n\s*\n", page):
            for sentence in re.split(r"(?<=[.!?।])\s+", " ".join(paragraph.split())):
                if sentence:
                    output.append((number, sentence))
    return output, blank

