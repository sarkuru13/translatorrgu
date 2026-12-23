"""Dictionary-based translation and cautious sentence matching."""

from __future__ import annotations

from difflib import SequenceMatcher
from typing import Any

from .dataset_loader import load_word_dictionary
from .preprocessing import detokenize, normalize_sentence, normalize_word, tokenize

LANGUAGES = {"galo", "english"}
SIMILARITY_THRESHOLD = 0.78


def _result(
    text: str, method: str, confidence: float | None, unknown: list[str], message: str
) -> dict[str, Any]:
    return {
        "translated_text": text,
        "method": method,
        "confidence": confidence,
        "unknown_words": unknown,
        "message": message,
        "sources": [],
    }


def _phrase_key(text: str) -> str:
    """Normalize phrase spacing while retaining Galo hyphenated forms."""
    import re

    value = normalize_word(text).replace("(", " ").replace(")", " ")
    value = " ".join(value.split())
    return re.sub(r"\s*([-'])\s*", r"\1", value)


class Translator:
    """Translation engine whose data can be replaced without code changes."""

    def __init__(
        self,
        word_rows: list[dict[str, Any]] | None = None,
        sentence_rows: list[dict[str, str]] | None = None,
        similarity_threshold: float = SIMILARITY_THRESHOLD,
    ) -> None:
        self.word_rows = load_word_dictionary() if word_rows is None else word_rows
        self.sentence_rows = [] if sentence_rows is None else sentence_rows
        self.similarity_threshold = similarity_threshold
        self.index = {"english": {}, "galo": {}}
        self.width = {}
        for lang, index in self.index.items():
            for row in self.word_rows:
                key = _phrase_key(row[lang])
                if key:
                    index.setdefault(key, []).append(row)
            self.width[lang] = max((len(tokenize(k)) for k in index), default=1)

    @staticmethod
    def _columns(source_language: str, target_language: str) -> tuple[str, str] | None:
        source, target = source_language.casefold(), target_language.casefold()
        if source not in LANGUAGES or target not in LANGUAGES or source == target:
            return None
        return ("galo", "english") if source == "galo" else ("english", "galo")

    def translate_word(
        self, text: str, source_language: str, target_language: str
    ) -> dict[str, Any]:
        """Translate from the dictionary, then try repeated sentence-pair evidence."""
        columns = self._columns(source_language, target_language)
        if columns is None:
            return _result(
                text, "Unsupported direction", None, [], "Choose Galo → English or English → Galo."
            )
        if not text.strip():
            return _result(text, "No input", None, [], "Enter a word to translate.")
        source_col, target_col = columns
        key = normalize_word(text)
        matching_rows = self.index[source_col].get(_phrase_key(key), [])
        if matching_rows:
            unique = list(dict.fromkeys(str(row[target_col]) for row in matching_rows))
            result = _result(
                "; ".join(unique),
                "Dictionary candidate match",
                None,
                [],
                "Candidate dictionary match from the source index; confirm the sense and spelling with a Galo speaker.",
            )
            result["sources"] = self._sources(matching_rows)
            return result
        inferred, score = self._infer_word(key, source_col, target_col)
        if inferred is not None:
            return _result(
                inferred,
                "Sentence-derived word suggestion",
                score,
                [],
                "Suggested from repeated sentence-pair patterns; verify with a fluent speaker.",
            )
        return _result(
            text,
            "Unknown word fallback",
            0.0,
            [text],
            "No dictionary entry found; the original word was preserved.",
        )

    @staticmethod
    def _sources(rows: list[dict[str, Any]]) -> list[dict[str, str]]:
        sources = []
        seen = set()
        for row in rows:
            page = str(row.get("source_pdf_page", "")).strip()
            printed = str(row.get("source_printed_page", "")).strip()
            pos = str(row.get("part_of_speech", "")).strip()
            key = (page, printed, pos)
            if key in seen:
                continue
            seen.add(key)
            sources.append({"PDF page": page, "Printed page": printed, "Part of speech": pos})
        return sources

    def _infer_word(
        self, source_key: str, source_col: str, target_col: str
    ) -> tuple[str | None, float]:
        """Infer a repeated token alignment heuristic from parallel sentence pairs.

        Equal-length tokenized pairs use positional co-occurrence. Unequal-length
        pairs contribute weaker sentence co-occurrence evidence. A candidate must
        recur in at least two distinct rows and win at least half of the evidence.
        """
        counts: dict[str, int] = {}
        rows_seen = 0
        sentence_source_col = "galo_sentence" if source_col == "galo" else "english_sentence"
        sentence_target_col = "english_sentence" if target_col == "english" else "galo_sentence"
        for row in self.sentence_rows:
            source_tokens = [
                normalize_word(token)
                for token in tokenize(row.get(sentence_source_col, ""))
                if any(char.isalpha() for char in token)
            ]
            target_tokens = [
                token
                for token in tokenize(row.get(sentence_target_col, ""))
                if any(char.isalpha() for char in token)
            ]
            positions = [index for index, token in enumerate(source_tokens) if token == source_key]
            if not positions or not target_tokens:
                continue
            rows_seen += 1
            candidates = (
                {target_tokens[index] for index in positions if index < len(target_tokens)}
                if len(source_tokens) == len(target_tokens)
                else set(target_tokens)
            )
            for candidate in candidates:
                counts[candidate] = counts.get(candidate, 0) + 1
        if not counts:
            return None, 0.0
        candidate, support = max(counts.items(), key=lambda item: item[1])
        score = support / rows_seen if rows_seen else 0.0
        if support < 2 or score < 0.5:
            return None, round(score, 3)
        return candidate, round(score, 3)

    def translate_sentence_exact(
        self, text: str, source_language: str, target_language: str
    ) -> dict[str, Any] | None:
        """Return an exact normalized sentence-pair match, or None."""
        columns = self._columns(source_language, target_language)
        if columns is None or not text.strip():
            return None
        source_col, target_col = (
            ("galo_sentence", "english_sentence")
            if columns == ("galo", "english")
            else ("english_sentence", "galo_sentence")
        )
        key = normalize_sentence(text)
        for row in self.sentence_rows:
            if normalize_sentence(row.get(source_col, "")) == key:
                return _result(
                    row[target_col],
                    "Exact sentence match",
                    1.0,
                    [],
                    "Stored sentence pair matched after basic normalization.",
                )
        return None

    def predict_translation(
        self, text: str, source_language: str, target_language: str
    ) -> dict[str, Any]:
        """Try exact/similar sentences, then dictionary and corpus-derived words."""
        columns = self._columns(source_language, target_language)
        if columns is None:
            return _result(
                text, "Unsupported direction", None, [], "Choose Galo → English or English → Galo."
            )
        if not text.strip():
            return _result("", "No input", None, [], "Enter text to translate.")
        exact = self.translate_sentence_exact(text, source_language, target_language)
        if exact:
            return exact

        source_col, target_col = (
            ("galo_sentence", "english_sentence")
            if columns == ("galo", "english")
            else ("english_sentence", "galo_sentence")
        )
        normalized = normalize_sentence(text)
        best_row: dict[str, str] | None = None
        best_score = 0.0
        if normalized:
            for row in self.sentence_rows:
                candidate = normalize_sentence(row.get(source_col, ""))
                score = SequenceMatcher(None, normalized, candidate).ratio() if candidate else 0.0
                if score > best_score:
                    best_score, best_row = score, row
        if best_row is not None and best_score >= self.similarity_threshold:
            return _result(
                best_row[target_col],
                "Similar sentence suggestion",
                round(best_score, 3),
                [],
                "Suggested from a similar stored sentence; this is not a guaranteed translation.",
            )

        # Sentence matching is available only when a reviewed parallel corpus
        # is explicitly supplied. The app currently uses dictionary lookup.
        source_col, target_col = columns
        tokens = tokenize(text)
        out: list[str] = []
        unknown: list[str] = []
        sources: list[dict[str, str]] = []
        inferred_scores: list[float] = []
        used_inference = False
        max_source_tokens = self.width[source_col]
        index = 0
        while index < len(tokens):
            token = tokens[index]
            if token.isalnum() or any(ch.isalpha() for ch in token) or token in {"-", "`"}:
                best = None
                best_end = index + 1
                for end in range(index + 1, min(len(tokens), index + max_source_tokens) + 1):
                    segment = tokens[index:end]
                    # Permit hyphens in lexical forms; never match across sentence punctuation.
                    if any(
                        not (
                            part.isalnum()
                            or any(ch.isalpha() for ch in part)
                            or part in {"-", "`", "'", "’"}
                        )
                        for part in segment
                    ):
                        break
                    phrase = detokenize(segment)
                    match_rows = self.index[source_col].get(_phrase_key(phrase))
                    if match_rows:
                        best = match_rows
                        best_end = end
                if best:
                    outputs = list(dict.fromkeys(str(row[target_col]) for row in best))
                    out.append(" / ".join(outputs))
                    sources.extend(self._sources(best))
                    translated = {
                        "method": "Dictionary candidate match",
                        "unknown_words": [],
                        "confidence": None,
                    }
                else:
                    if token in {"-", "`"}:
                        out.append(token)
                        translated = {
                            "method": "Punctuation",
                            "unknown_words": [],
                            "confidence": None,
                        }
                    else:
                        translated = self.translate_word(token, source_language, target_language)
                        out.append(translated["translated_text"])
                        unknown.extend(translated["unknown_words"])
                        sources.extend(translated.get("sources", []))
                    best_end = index + 1
                if translated["method"] == "Sentence-derived word suggestion":
                    used_inference = True
                    inferred_scores.append(translated["confidence"] or 0.0)
            else:
                out.append(token)
                best_end = index + 1
            index = best_end
        unknown = list(dict.fromkeys(unknown))
        method = (
            "Dictionary substitutions with corpus-derived suggestions"
            if used_inference
            else "Dictionary-based word substitution"
        )
        confidence = (
            round(sum(inferred_scores) / len(inferred_scores), 3) if inferred_scores else None
        )
        message = "This uses dictionary candidates and preserves source word order. It does not translate grammar, inflection, or sentence structure; review the result with a fluent speaker."
        result = _result(detokenize(out), method, confidence, unknown, message)
        result["sources"] = sources
        return result


_DEFAULT_TRANSLATOR: Translator | None = None


def _default() -> Translator:
    global _DEFAULT_TRANSLATOR
    if _DEFAULT_TRANSLATOR is None:
        _DEFAULT_TRANSLATOR = Translator()
    return _DEFAULT_TRANSLATOR


def translate_word(text: str, source_language: str, target_language: str) -> dict[str, Any]:
    """Module-level convenience wrapper for dictionary word lookup."""
    return _default().translate_word(text, source_language, target_language)


def translate_sentence_exact(
    text: str, source_language: str, target_language: str
) -> dict[str, Any] | None:
    """Module-level convenience wrapper for exact sentence matching."""
    return _default().translate_sentence_exact(text, source_language, target_language)


def predict_translation(text: str, source_language: str, target_language: str) -> dict[str, Any]:
    """Module-level convenience wrapper for the full fallback strategy."""
    return _default().predict_translation(text, source_language, target_language)
