"""Reusable text normalization and tokenization helpers.

These deliberately use language-neutral rules. Update them only when verified
linguistic guidance is available.
"""

from __future__ import annotations

import re
import unicodedata

_TOKEN_PATTERN = re.compile(r"\w+(?:['’]\w+)*|[^\w\s]", flags=re.UNICODE)


def normalize_unicode(text: str) -> str:
    """Normalize Unicode to NFC without changing the user's stored text."""
    return unicodedata.normalize("NFC", text)


def normalize_word(text: str) -> str:
    """Return a lowercase, whitespace-trimmed key for word lookup."""
    return " ".join(normalize_unicode(text).casefold().split())


def normalize_sentence(text: str) -> str:
    """Normalize case, whitespace, and terminal punctuation for matching."""
    value = " ".join(normalize_unicode(text).casefold().split())
    return re.sub(r"[.!?…]+$", "", value).strip()


def tokenize(text: str) -> list[str]:
    """Split text into words and punctuation tokens, preserving punctuation."""
    return _TOKEN_PATTERN.findall(normalize_unicode(text))


def detokenize(tokens: list[str]) -> str:
    """Join tokens with ordinary spacing and attach common punctuation."""
    result = ""
    no_space_before = set(".,!?;:%)]}…'’-")
    no_space_after = set("([{'‘-`")
    for token in tokens:
        if not result:
            result = token
        elif token in no_space_before or result[-1] in no_space_after:
            result += token
        else:
            result += " " + token
    return result


def terms(s):
    return {t for t in tokenize(normalize_word(s)) if any(c.isalpha() for c in t)}


def split(text):
    return [s.strip() for s in re.split(r"(?<=[.!?।])\s+|\n+", text) if s.strip()]
