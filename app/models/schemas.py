from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ValidityLabel(str, Enum):
    VALID = "VALID"
    NEEDS_IMPROVEMENT = "NEEDS_IMPROVEMENT"
    INVALID = "INVALID"


class ClassifierSource(str, Enum):
    RULE_ENGINE = "rule_engine"
    ALL_MINILM_L6_V2 = "all_minilm_l6_v2"
    ZERO_SHOT_DEBERTA = "zero_shot_deberta"


class SuggestionSource(str, Enum):
    LOCAL_LLM = "local_llm"
    GPT_4O = "gpt_4o"
    FALLBACK = "fallback"
    CLARIFICATION = "clarification"
    DISABLED = "disabled"


class RemarkRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=False)

    remark: str = Field(..., min_length=1, max_length=2000)
    generate_suggestions: bool = True

    @field_validator("remark")
    @classmethod
    def reject_null_bytes(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("Remark contains an invalid null byte.")
        return value


class BatchRemarkRequest(BaseModel):
    remarks: list[str] = Field(..., min_length=1, max_length=50)
    generate_suggestions: bool = False

    @field_validator("remarks")
    @classmethod
    def validate_remarks(cls, values: list[str]) -> list[str]:
        for value in values:
            if not value or len(value) > 2000:
                raise ValueError("Each remark must contain 1 to 2000 characters.")
            if "\x00" in value:
                raise ValueError("A remark contains an invalid null byte.")
        return values


class RuleResult(BaseModel):
    matched: bool
    rule_code: str | None = None
    reason: str | None = None


class ScoreBreakdown(BaseModel):
    valid: float = Field(ge=0.0, le=1.0)
    needs_improvement: float = Field(ge=0.0, le=1.0)
    invalid: float = Field(ge=0.0, le=1.0)


class ValidationResponse(BaseModel):
    request_id: str
    remark: str
    normalized_remark: str
    classification: ValidityLabel
    confidence: float = Field(ge=0.0, le=1.0)
    confidence_is_calibrated: bool = False
    reason_code: str
    reason: str
    classified_by: ClassifierSource
    scores: ScoreBreakdown | None = None
    rule_engine: RuleResult
    suggestions: list[str] = Field(default_factory=list, max_length=2)
    suggestion_source: SuggestionSource
    suggestion_notice: str = ""
    processing_ms: float = Field(ge=0.0)
    timestamp_utc: datetime


class BatchValidationResponse(BaseModel):
    results: list[ValidationResponse]
    count: int
    processing_ms: float


class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    environment: str
    model_ready: bool
    model_source: str | None = None
    model_message: str
    gpt_suggestions_enabled: bool
    gpt_configured: bool


class SuggestionPayload(BaseModel):
    suggestions: list[str] = Field(..., min_length=2, max_length=2)

    @field_validator("suggestions")
    @classmethod
    def validate_two_sentences(cls, values: list[str]) -> list[str]:
        cleaned = [v.strip() for v in values if v and v.strip()]
        if len(cleaned) != 2:
            raise ValueError("Exactly two non-empty suggestions are required.")
        return cleaned


# ── Typing Assist Schemas ─────────────────────────────────────────────────────

class AssistRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=False)

    text: str = Field(..., min_length=1, max_length=2000)

    @field_validator("text")
    @classmethod
    def reject_null_bytes(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("Text contains an invalid null byte.")
        return value


class SpellError(BaseModel):
    word: str
    offset: int
    length: int
    suggestions: list[str] = Field(default_factory=list)


class ContextHint(BaseModel):
    type: str
    message: str
    severity: str  # "warning" | "info"


class CompletionSuggestion(BaseModel):
    text: str
    score: float


class AssistResponse(BaseModel):
    spell_errors: list[SpellError] = Field(default_factory=list)
    context_hints: list[ContextHint] = Field(default_factory=list)
    completions: list[CompletionSuggestion] = Field(default_factory=list)
