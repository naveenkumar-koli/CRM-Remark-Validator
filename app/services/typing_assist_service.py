from __future__ import annotations

import logging
import re

from app.services.remark_editor import copyedits, distinct_rewrites, prepare_rewrite

logger = logging.getLogger(__name__)

# ── Sales-domain whitelist (never flag these as spelling errors) ───────────────
_DOMAIN_WHITELIST: set[str] = {
    "rera", "emi", "otp", "crm", "nri", "noc", "fsi", "tdr", "huf",
    "gst", "pan", "kyc", "aml", "fema", "agm", "uds", "bua", "sba",
    "okc", "oc", "cc", "poc", "roi", "loi", "mou", "spv", "emd",
    "sla", "npa", "llp", "pvt", "ltd", "llb", "ca", "cs",
    "whatsapp", "zoom", "creid", "subvention", "tripartite",
    "vastu", "vaastu", "allottee", "allotment", "disbursal",
    "disbursement", "reassign", "prepossession", "sq", "sqft",
    "bhk", "1bhk", "2bhk", "3bhk", "4bhk", "sqm", "lakh", "lakhs",
    "cr", "crore", "crores", "amt", "bal", "amt",
    "followup", "callback", "callout", "checklist",
}

class TypingAssistService:
    """Spelling and source-grounded feedback for the active remark."""

    def __init__(self) -> None:
        self._spell_checker = None

    def _get_spell_checker(self):
        if self._spell_checker is None:
            try:
                from spellchecker import SpellChecker  # pyspellchecker
                self._spell_checker = SpellChecker(language="en")
                logger.info("TypingAssistService: spell checker loaded (pyspellchecker)")
            except ImportError:
                logger.warning("pyspellchecker not installed; spell check disabled. Run: pip install pyspellchecker")
        return self._spell_checker

    def check_spelling(self, text: str) -> list[dict]:
        """
        Returns a list of spelling errors found in *text*.
        Each entry: {"word": str, "offset": int, "length": int, "suggestions": list[str]}
        """
        checker = self._get_spell_checker()
        if not checker or not text.strip():
            return []

        errors: list[dict] = []
        # Tokenise keeping track of character positions
        for match in re.finditer(r"[A-Za-z']+", text):
            word = match.group()
            bare = word.strip("'")  # strip surrounding apostrophes

            # Skip short words, domain whitelist, ALL-CAPS abbreviations
            if (
                len(bare) < 3
                or bare.lower() in _DOMAIN_WHITELIST
                or bare.isupper()
                or bare[0].isupper() and bare[1:].islower() and len(bare) <= 3
            ):
                continue

            misspelled = checker.unknown([bare])
            if misspelled:
                candidates = list(checker.candidates(bare) or [])
                # Filter candidates: keep only words close to original length
                good = [c for c in candidates if abs(len(c) - len(bare)) <= 3]
                errors.append({
                    "word": word,
                    "offset": match.start(),
                    "length": len(word),
                    "suggestions": good[:5],
                })

        return errors

    def get_context_hints(self, text: str) -> list[dict]:
        return []

    def get_completions(self, partial_text: str, top_k: int = 2) -> list[dict]:
        text = prepare_rewrite(partial_text).text
        if len(text.split()) < 2:
            return []
        edits = distinct_rewrites(text, copyedits(text))
        return [{"text": edit, "score": 1.0} for edit in edits[:top_k]]

    def assist(self, text: str) -> dict:
        return {
            "spell_errors": self.check_spelling(text),
            "context_hints": self.get_context_hints(text),
            "completions": self.get_completions(text),
        }
