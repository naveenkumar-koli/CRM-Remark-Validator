from __future__ import annotations

import json
import re
from pathlib import Path

from app.models.schemas import RuleResult
from app.services.preprocessing import normalized_for_rules

_ONLY_NUMBERS_RE = re.compile(r"^[\d\s.,:+\-/()]+$")
_ONLY_SYMBOLS_RE = re.compile(r"^[^A-Za-z0-9]+$")
_REPEATED_CHAR_RE = re.compile(r"^(.)\1{3,}$", re.IGNORECASE)
_REPEATED_TOKEN_RE = re.compile(r"^([A-Za-z]+)(?:\s+\1){2,}$", re.IGNORECASE)


class RuleEngine:
    """High-confidence deterministic rules only.

    Ambiguous semantic quality decisions deliberately remain in the ML layer.
    """

    def __init__(self, rules_path: Path | None = None) -> None:
        if rules_path is None:
            rules_path = Path(__file__).resolve().parent.parent / "data" / "rules.json"
        with rules_path.open("r", encoding="utf-8") as handle:
            config = json.load(handle)

        self.placeholder_phrases = {p.casefold().strip() for p in config["placeholder_phrases"]}
        self.administrative_phrases = {p.casefold().strip() for p in config["administrative_phrases"]}
        self.keyboard_gibberish = {p.casefold().strip() for p in config["keyboard_gibberish"]}

    def evaluate(self, remark: str) -> RuleResult:
        raw = remark.strip()
        if not raw:
            return self._match("EMPTY_REMARK", "The remark is blank and does not contain CRM information.")

        compact = re.sub(r"\s+", "", raw)
        if len(compact) < 2:
            return self._match("TOO_SHORT", "The remark is too short to contain useful CRM information.")

        if _ONLY_SYMBOLS_RE.fullmatch(raw):
            return self._match("SYMBOLS_ONLY", "The remark contains only symbols and is not usable CRM information.")

        if _ONLY_NUMBERS_RE.fullmatch(raw) and not re.search(r"[A-Za-z]", raw):
            return self._match("NUMERIC_ONLY", "The remark contains only numeric content and is not a meaningful sales remark.")

        normalized = normalized_for_rules(raw)

        if normalized in self.placeholder_phrases:
            return self._match(
                "PLACEHOLDER_TEXT",
                "The remark matches a known placeholder and does not describe the customer interaction or outcome.",
            )

        if normalized in self.administrative_phrases:
            return self._match(
                "ADMINISTRATIVE_TEXT",
                "The remark is administrative text rather than a customer or sales interaction note.",
            )

        if normalized in self.keyboard_gibberish:
            return self._match("GIBBERISH", "The remark appears to be keyboard or test text rather than a sales note.")

        if _REPEATED_CHAR_RE.fullmatch(compact):
            return self._match("REPEATED_CHARACTERS", "The remark contains repeated characters and no usable sales information.")

        if _REPEATED_TOKEN_RE.fullmatch(normalized):
            return self._match("REPEATED_WORD", "The remark repeats the same word and does not provide usable CRM detail.")

        alnum_chars = sum(ch.isalnum() for ch in raw)
        if alnum_chars < 3:
            return self._match("LOW_INFORMATION", "The remark does not contain enough readable information to evaluate.")

        return RuleResult(matched=False)

    @staticmethod
    def _match(code: str, reason: str) -> RuleResult:
        return RuleResult(matched=True, rule_code=code, reason=reason)
