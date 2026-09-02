from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class HeuristicResult:
    matched: bool
    code: str = ""
    label: str = ""   # 'invalid' or 'needs_improvement'
    reason: str = ""


# Patterns
_EXTENSION_RE = re.compile(
    r"^(ext(?:ension)?\s*[#:]?\s*\d+|\d{3,6})$",
    re.IGNORECASE,
)
_PHONE_RE = re.compile(r"^[\d\s().+\-]{7,20}$")
_EMAIL_RE = re.compile(r"^[\w._%+\-]+@[\w.\-]+\.[a-z]{2,}$", re.IGNORECASE)

# Short call disposition phrases starting with known verbs
_CALL_VERB_START = re.compile(
    r"^(hung up|disconnected|no answer|voicemail|busy|callback|call back)",
    re.IGNORECASE,
)

# "No X" patterns — indicates absence without useful detail
_NO_PATTERN = re.compile(
    r"^no\s+(it\s+dept|it\s+department|it\s+person|it\s+team|dept|department|"
    r"decision|manager|contact|person|requirement|project|plans?|need|data|answer|response)",
    re.IGNORECASE,
)

# Allocation data pattern
_ALLOCATION_RE = re.compile(r"alloc", re.IGNORECASE)

# Follow-up / callback intent — sales-related but vague → NEEDS_IMPROVEMENT
_FOLLOWUP_RE = re.compile(
    r"^(need\s+to\s+follow[\s-]?up|needs?\s+follow[\s-]?up|will\s+follow[\s-]?up|"
    r"follow[\s-]?up|to\s+follow[\s-]?up|follow[\s-]?up\s+done|follow[\s-]?up\s+scheduled|"
    r"pending\s+follow[\s-]?up|call\s*back|callback|will\s+call\s+back|need\s+to\s+call\s+back)",
    re.IGNORECASE,
)

# Short action-only remarks (e.g. "Discussed pricing with client") → NEEDS_IMPROVEMENT
_SHORT_ACTION_RE = re.compile(
    r"^(discussed|called|emailed|sent|shared|spoke|talked|connected|reached|met|visited)\b",
    re.IGNORECASE,
)


class HeuristicFilter:
    """Tier-2 structural heuristics applied before the ML model.

    Catches patterns the zero-shot model consistently misclassifies:
    - Extension / phone numbers only
    - Email addresses without context
    - Very short call dispositions with no outcome
    - Allocation data variants
    - 'No X' patterns without meaningful detail
    """

    def evaluate(self, remark: str) -> HeuristicResult:
        raw = remark.strip()
        if not raw:
            return HeuristicResult(matched=False)

        # Compute word count once — used by multiple checks below
        word_count = len(raw.split())

        if _EXTENSION_RE.fullmatch(raw):
            return HeuristicResult(
                matched=True,
                code="EXTENSION_NUMBER",
                label="invalid",
                reason="The remark is just an extension or phone number with no customer interaction or outcome.",
            )

        # Pure phone number (digits/spaces/dashes only)
        if _PHONE_RE.fullmatch(raw) and re.search(r"\d", raw):
            return HeuristicResult(
                matched=True,
                code="PHONE_NUMBER_ONLY",
                label="invalid",
                reason="The remark contains only a phone number and no CRM interaction detail.",
            )

        # Standalone email address with no surrounding context
        if _EMAIL_RE.fullmatch(raw):
            return HeuristicResult(
                matched=True,
                code="EMAIL_ONLY",
                label="invalid",
                reason="The remark is just an email address with no customer interaction detail.",
            )

        # Allocation data pattern (short phrase containing 'alloc')
        if _ALLOCATION_RE.search(raw) and len(raw.split()) <= 4:
            return HeuristicResult(
                matched=True,
                code="ALLOCATION_DATA",
                label="invalid",
                reason="The remark appears to be an internal data allocation tag with no customer interaction detail.",
            )

        # "No X" pattern with no meaningful continuation
        no_match = _NO_PATTERN.match(raw)
        if no_match and len(raw.split()) <= 8:
            return HeuristicResult(
                matched=True,
                code="NO_INFORMATION_PATTERN",
                label="invalid",
                reason="The remark indicates absence of a department, person, or requirement without useful CRM detail.",
            )

        # Bare call dispositions (e.g. "hung up", "no answer", "voicemail", "busy")
        if _CALL_VERB_START.match(raw) and len(raw.split()) <= 6:
            return HeuristicResult(
                matched=True,
                code="BARE_CALL_DISPOSITION",
                label="invalid",
                reason="The remark is a bare call disposition with no outcome, customer response, or next action.",
            )

        # Follow-up / callback intent remarks — vague but sales-related → NEEDS_IMPROVEMENT
        # Checked before the short-remark block so these are never wrongly marked INVALID.
        if _FOLLOWUP_RE.fullmatch(raw) or (_FOLLOWUP_RE.match(raw) and word_count <= 5):
            return HeuristicResult(
                matched=True,
                code="FOLLOWUP_ONLY",
                label="needs_improvement",
                reason="The remark indicates a follow-up is needed but lacks specific customer context, topic, or next-action detail.",
            )

        # Very short remark — 2 words or fewer → invalid
        # NOTE: 3-word remarks pass through to the ML model for fairer classification.
        if word_count <= 2:
            return HeuristicResult(
                matched=True,
                code="TOO_VAGUE",
                label="invalid",
                reason="The remark is too short to capture a meaningful customer interaction or outcome.",
            )

        # Short action-only remarks with no outcome → NEEDS_IMPROVEMENT
        if _SHORT_ACTION_RE.match(raw) and word_count <= 6:
            return HeuristicResult(
                matched=True,
                code="INCOMPLETE_ACTION",
                label="needs_improvement",
                reason="The remark records a brief action but lacks the outcome, customer response, or next step to be fully useful.",
            )

        return HeuristicResult(matched=False)
