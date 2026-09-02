from __future__ import annotations

import re
import unicodedata

_WHITESPACE_RE = re.compile(r"\s+")


def normalize_remark(text: str) -> str:
    """Normalize user text without destroying meaningful capitalization or punctuation."""
    normalized = unicodedata.normalize("NFKC", text)
    normalized = _WHITESPACE_RE.sub(" ", normalized).strip()
    return normalized


def normalized_for_rules(text: str) -> str:
    normalized = normalize_remark(text).casefold()
    normalized = re.sub(r"[\s._-]+", " ", normalized).strip()
    return normalized
