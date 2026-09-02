"""
Typing Assist Service
=====================
Provides three real-time assistance layers for the CRM remark textarea:

  Layer 1 – Spell Check      (pyspellchecker, pure-Python, no model needed)
  Layer 2 – Context Hints    (rule-based keyword analysis, zero dependencies)
  Layer 3 – Line Completions (sentence-transformers nearest-phrase, already in stack)

All three are designed to respond in < 300 ms on CPU so they feel instantaneous.
"""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    pass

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

# ── Context-hint patterns: what is a "complete" CRM remark? ───────────────────
_OUTCOME_PATTERNS = [
    r"\b(agreed|confirmed|interested|declined|rejected|cancelled|signed|booked|registered|purchased|paid|resolved|happy|satisfied|complained|escalated|referred|visited|called|met|spoke|discussed|informed|explained|shared|sent|received|pending|awaiting|scheduled|rescheduled|completed|done|closed)\b",
]
_NEXT_ACTION_PATTERNS = [
    r"\b(follow[- ]?up|callback|next\s+contact|will\s+(call|try|send|share|meet|contact|schedule|arrange|visit|check)|scheduled\s+for|arranged\s+for|planned\s+for|to\s+be\s+(done|sent|submitted|completed|resolved)|escalated\s+to|referred\s+to|waiting\s+for|awaiting)\b",
]
_DATE_PATTERNS = [
    r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}[/-]\d{1,2}[/-]\d{1,2}|monday|tuesday|wednesday|thursday|friday|saturday|sunday|today|tomorrow|next\s+week|next\s+month|\[date\]|\[follow[- ]?up\s+date\]|\[next\s+contact\])\b",
]


def _has_pattern(text: str, patterns: list[str]) -> bool:
    lower = text.lower()
    return any(re.search(p, lower) for p in patterns)


class TypingAssistService:
    """
    Real-time typing assistance for CRM remarks.
    Instantiate once at startup; all public methods are synchronous and fast.
    """

    def __init__(self, phrase_bank_path: Path | None = None) -> None:
        self._spell_checker = None   # lazy-loaded on first spell-check call
        self._embedder = None         # lazy-loaded on first completion call
        self._phrase_bank: list[str] = []
        self._phrase_embeddings = None  # numpy array, built on first completion call
        self._phrase_bank_path = phrase_bank_path or (
            Path(__file__).resolve().parent.parent / "data" / "crm_phrase_bank.json"
        )
        self._load_phrase_bank()

    # ── Phrase Bank ────────────────────────────────────────────────────────────

    def _load_phrase_bank(self) -> None:
        try:
            with self._phrase_bank_path.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
            self._phrase_bank = [str(p) for p in data.get("phrases", []) if p]
            logger.info("TypingAssistService: loaded %d phrases from phrase bank", len(self._phrase_bank))
        except Exception:
            logger.exception("TypingAssistService: failed to load phrase bank; completions disabled")
            self._phrase_bank = []

    # ── Layer 1: Spell Check ───────────────────────────────────────────────────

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

    # ── Layer 2: Context Hints ─────────────────────────────────────────────────

    def get_context_hints(self, text: str) -> list[dict]:
        """
        Analyses *text* and returns a list of missing CRM remark elements.
        Each entry: {"type": str, "message": str, "severity": "warning"|"info"}
        Only fires when enough text has been entered (min 5 words).
        """
        words = text.strip().split()
        if len(words) < 5:
            return []

        hints: list[dict] = []

        # Check for outcome/action verb
        if not _has_pattern(text, _OUTCOME_PATTERNS):
            hints.append({
                "type": "missing_outcome",
                "message": "Missing: customer outcome (e.g. agreed, confirmed, visited)",
                "severity": "warning",
            })

        # Check for next action
        if not _has_pattern(text, _NEXT_ACTION_PATTERNS):
            hints.append({
                "type": "missing_next_action",
                "message": "Missing: next action (e.g. follow-up, callback, scheduled for)",
                "severity": "warning",
            })

        # Check for date/timeframe
        if not _has_pattern(text, _DATE_PATTERNS):
            hints.append({
                "type": "missing_date",
                "message": "Add a date or timeframe for completeness",
                "severity": "info",
            })

        # Very short remark
        if len(words) < 8:
            hints.append({
                "type": "too_brief",
                "message": "Remark is brief — add more detail for a quality record",
                "severity": "info",
            })

        return hints

    # ── Layer 3: Completion Suggestions ───────────────────────────────────────

    def _get_embedder(self):
        if self._embedder is None:
            try:
                from sentence_transformers import SentenceTransformer
                self._embedder = SentenceTransformer("all-MiniLM-L6-v2")
                logger.info("TypingAssistService: sentence-transformer embedder loaded")
            except Exception:
                logger.exception("TypingAssistService: could not load sentence-transformer; completions disabled")
        return self._embedder

    def _get_phrase_embeddings(self):
        if self._phrase_embeddings is None and self._phrase_bank:
            embedder = self._get_embedder()
            if embedder is None:
                return None
            try:
                import numpy as np
                logger.info("TypingAssistService: building phrase-bank embeddings for %d phrases…", len(self._phrase_bank))
                raw = embedder.encode(self._phrase_bank, convert_to_numpy=True, show_progress_bar=False)
                # L2-normalise for cosine similarity via dot product
                norms = np.linalg.norm(raw, axis=1, keepdims=True)
                self._phrase_embeddings = raw / np.clip(norms, 1e-10, None)
                logger.info("TypingAssistService: phrase-bank embeddings ready")
            except Exception:
                logger.exception("TypingAssistService: failed to build phrase embeddings")
        return self._phrase_embeddings

    def get_completions(self, partial_text: str, top_k: int = 2) -> list[dict]:
        """
        Returns up to *top_k* completion suggestions for *partial_text*.
        Each entry: {"text": str, "score": float}
        Only fires when the user has typed at least 3 words.
        """
        words = partial_text.strip().split()
        if len(words) < 3 or not self._phrase_bank:
            return []

        embedder = self._get_embedder()
        if embedder is None:
            return self._rule_completions(partial_text, top_k)

        phrase_embeddings = self._get_phrase_embeddings()
        if phrase_embeddings is None:
            return self._rule_completions(partial_text, top_k)

        try:
            import numpy as np
            query_vec = embedder.encode([partial_text], convert_to_numpy=True, show_progress_bar=False)[0]
            norm = np.linalg.norm(query_vec)
            query_vec = query_vec / max(norm, 1e-10)

            scores = phrase_embeddings @ query_vec  # cosine similarities
            top_indices = np.argsort(scores)[::-1][:top_k]

            results = []
            for idx in top_indices:
                score = float(scores[idx])
                if score > 0.25:  # minimum relevance threshold
                    results.append({"text": self._phrase_bank[int(idx)], "score": round(score, 4)})
            return results
        except Exception:
            logger.exception("TypingAssistService: completion inference failed; using rule fallback")
            return self._rule_completions(partial_text, top_k)

    def _rule_completions(self, partial_text: str, top_k: int) -> list[dict]:
        """Keyword-match fallback when sentence-transformers unavailable."""
        lower = partial_text.lower()
        keywords = re.findall(r"\b[a-z]{4,}\b", lower)
        scored: list[tuple[float, str]] = []
        for phrase in self._phrase_bank:
            phrase_lower = phrase.lower()
            hits = sum(1 for kw in keywords if kw in phrase_lower)
            if hits > 0:
                scored.append((hits / max(len(keywords), 1), phrase))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [{"text": p, "score": round(s, 4)} for s, p in scored[:top_k]]

    # ── Combined endpoint helper ───────────────────────────────────────────────

    def assist(self, text: str) -> dict:
        """Run all three layers and return combined result dict."""
        return {
            "spell_errors": self.check_spelling(text),
            "context_hints": self.get_context_hints(text),
            "completions": self.get_completions(text),
        }
