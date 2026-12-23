"""Research workflow and backwards-compatible imports."""

from .documents import segments
from .ollama_client import OllamaError
from .preprocessing import normalize_word, terms
from .reviews import REVIEWS_DB, connect, discard, records, review, save

__all__ = [
    "REVIEWS_DB",
    "connect",
    "save",
    "review",
    "discard",
    "records",
    "segments",
    "retrieve",
    "terms",
    "translate",
]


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


def translate(
    engine, rows, text, source, client=None, model="gemma3:1b", origin="Text", index=None
):
    if source not in ("english", "galo") or not text.strip():
        raise ValueError("Enter Galo or English text.")
    target = "galo" if source == "english" else "english"
    examples = retrieve(text, source, rows)
    exact = list(
        dict.fromkeys(
            r[target] for r in examples if normalize_word(text) == normalize_word(r[source])
        )
    )
    warning = baseline = ""
    retrieval_error = ""
    if index is not None and not exact:
        try:
            hits = index.search(text)
            known = {(r["english"], r["galo"]) for r in examples}
            examples = (
                examples[:2]
                + [h for h in hits if (h["english"], h["galo"]) not in known][:3]
                + examples[2:]
            )
            examples = examples[:5]
        except (OSError, ValueError, KeyError, TypeError) as exc:
            retrieval_error = str(exc)
    if exact:
        result = dict(
            translated_text=" / ".join(exact),
            method="Reviewed pair" if len(exact) == 1 else "Multiple reviewed meanings",
            unknown_words=[],
            sources=[],
        )
    else:
        direct = engine.translate_word(text, source, target)
        result = direct if direct["sources"] else engine.predict_translation(text, source, target)
        if client and not direct["sources"] and (result["sources"] or examples):
            baseline = result["translated_text"]
            try:
                context = [
                    dict(
                        english_sentence=r["english"],
                        galo_sentence=r["galo"],
                        verified="true" if r["reviewed"] else "candidate",
                    )
                    for r in examples
                ]
                draft = client.suggest_translation(
                    text, source, target, model, engine.word_rows, context, result["unknown_words"]
                )
                if terms(draft["translated_text"]) <= terms(text):
                    warning = "AI returned only input words or no usable text."
                else:
                    result = draft
            except OllamaError as exc:
                warning = str(exc)
    return {
        source: text,
        target: result["translated_text"],
        "origin": origin,
        "method": result["method"],
        "unmatched": len(result["unknown_words"]),
        "unknown": ", ".join(result["unknown_words"]),
        "warning": warning,
        "pages": ", ".join(dict.fromkeys(s["PDF page"] for s in result["sources"])),
        "dictionary_draft": baseline,
        "examples": examples,
        "retrieval_error": retrieval_error,
    }
