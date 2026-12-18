from __future__ import annotations

import asyncio
import logging
import time
import uuid
from datetime import datetime, timezone
from threading import Event

from app.config import Settings
from app.models.schemas import (
    ClassifierSource,
    RuleResult,
    SuggestionSource,
    ValidationResponse,
    ValidityLabel,
)
from app.services.heuristic_filter import HeuristicFilter
from app.services.preprocessing import normalize_remark
from app.services.remark_editor import prepare_rewrite
from app.services.rule_engine import RuleEngine
from app.services.semantic_scorer import SentenceTransformerScorer
from app.services.suggestion_service import SuggestionService

logger = logging.getLogger(__name__)


class ValidationService:
    def __init__(
        self,
        settings: Settings,
        rule_engine: RuleEngine,
        heuristic_filter: HeuristicFilter,
        semantic_scorer: SentenceTransformerScorer,
        suggestion_service: SuggestionService,
    ) -> None:
        self.settings = settings
        self.rule_engine = rule_engine
        self.heuristic_filter = heuristic_filter
        self.semantic_scorer = semantic_scorer
        self.suggestion_service = suggestion_service

    async def validate(
        self,
        remark: str,
        generate_suggestions: bool = True,
        request_id: str | None = None,
    ) -> ValidationResponse:
        result = await self.classify(remark, request_id)
        return await self.finish(result, generate_suggestions)

    async def classify(self, remark: str, request_id: str | None = None) -> ValidationResponse:
        started = time.perf_counter()
        request_id = request_id or str(uuid.uuid4())
        normalized = normalize_remark(remark)

        # ── Tier 1: Deterministic rule engine ─────────────────────────────────
        rule_result = self.rule_engine.evaluate(normalized)
        if rule_result.matched:
            classification = ValidityLabel.INVALID
            confidence = 1.0
            scores = None
            classified_by = ClassifierSource.RULE_ENGINE
            reason_code = rule_result.rule_code or "RULE_REJECTED"
            reason = rule_result.reason or "The remark failed a high-confidence validation rule."
        else:
            # ── Tier 2: Structural heuristics ──────────────────────────────────
            heuristic_result = self.heuristic_filter.evaluate(normalized)
            if heuristic_result.matched:
                classification = (
                    ValidityLabel.NEEDS_IMPROVEMENT
                    if heuristic_result.label == "needs_improvement"
                    else ValidityLabel.INVALID
                )
                confidence = 0.90 if heuristic_result.label == "needs_improvement" else 0.95
                scores = None
                classified_by = ClassifierSource.RULE_ENGINE  # treated same as rule
                reason_code = heuristic_result.code or "HEURISTIC_REJECTED"
                reason = heuristic_result.reason or "The remark failed a structural quality check."
            else:
                # ── Tier 3: Sentence-Transformer semantic scorer ────────────────
                classification, confidence, scores = await asyncio.to_thread(
                    self.semantic_scorer.classify, normalized
                )
                classified_by = ClassifierSource.ALL_MINILM_L6_V2
                reason_code, reason = self._semantic_reason(classification, normalized)

        return ValidationResponse(
            request_id=request_id,
            remark=remark,
            normalized_remark=normalized,
            classification=classification,
            confidence=round(confidence, 6),
            confidence_is_calibrated=False,
            reason_code=reason_code,
            reason=reason,
            classified_by=classified_by,
            scores=scores,
            rule_engine=rule_result if rule_result.matched else RuleResult(matched=False),
            suggestion_source=SuggestionSource.DISABLED,
            processing_ms=round((time.perf_counter() - started) * 1000.0, 2),
            timestamp_utc=datetime.now(timezone.utc),
        )

    async def finish(
        self,
        result: ValidationResponse,
        enabled: bool,
        *,
        cancelled: Event | None = None,
    ) -> ValidationResponse:
        started = time.perf_counter()

        suggestions = await self._rewrite_fields(result.remark, result.classification, result.reason,
                                                 result.reason_code, enabled, cancelled)
        final = result.model_copy(update={
            **suggestions,
            "processing_ms": round(result.processing_ms + (time.perf_counter() - started) * 1000.0, 2),
            "timestamp_utc": datetime.now(timezone.utc),
        })
        self._log_result(final.request_id, final.classification, final.classified_by, final.processing_ms,
                         final.normalized_remark)
        return final

    async def _rewrite_fields(self, remark: str, classification: ValidityLabel, reason: str,
                              reason_code: str, enabled: bool, cancelled: Event | None = None) -> dict[str, object]:
        if not enabled or not self.settings.enable_gpt_suggestions:
            return {"suggestions": [], "suggestion_source": SuggestionSource.DISABLED, "suggestion_notice": ""}
        prepared = prepare_rewrite(remark, reason_code)
        suggestions, source = await asyncio.to_thread(
            self.suggestion_service.generate, remark, classification, reason, enabled,
            reason_code=reason_code, cancelled=cancelled, prepared=prepared,
        )
        notice = prepared.notice
        if prepared.parts and not suggestions and source == SuggestionSource.CLARIFICATION:
            notice = f"{notice} A distinct rewrite could not be verified.".strip()
        return {"suggestions": suggestions, "suggestion_source": source, "suggestion_notice": notice}

    async def validate_bulk(
        self,
        remarks: list[str],
        generate_suggestions: bool = False,
    ) -> list[dict[str, object]]:
        """High-efficiency batch validation for bulk files (e.g. 1,000+ remarks)."""
        started = time.perf_counter()
        normalized_list = [normalize_remark(str(r if r is not None else "")) for r in remarks]
        total = len(normalized_list)

        results: list[dict[str, object] | None] = [None] * total
        ml_indices: list[int] = []
        ml_inputs: list[str] = []

        # Tier 1 + Tier 2: Fast deterministic passes (rule engine + heuristics)
        for i, normalized in enumerate(normalized_list):
            rule_result = self.rule_engine.evaluate(normalized)
            if rule_result.matched:
                results[i] = {
                    "original_remark": remarks[i],
                    "normalized_remark": normalized,
                    "classification": ValidityLabel.INVALID,
                    "display_label": "Invalid",
                    "confidence": 1.0,
                    "reason_code": rule_result.rule_code or "RULE_REJECTED",
                    "reason": rule_result.reason or "Failed deterministic rule check.",
                    "classified_by": ClassifierSource.RULE_ENGINE.value,
                    "suggestions": [],
                }
                continue

            heuristic_result = self.heuristic_filter.evaluate(normalized)
            if heuristic_result.matched:
                heuristic_label = (
                    ValidityLabel.NEEDS_IMPROVEMENT
                    if heuristic_result.label == "needs_improvement"
                    else ValidityLabel.INVALID
                )
                heuristic_confidence = 0.90 if heuristic_result.label == "needs_improvement" else 0.95
                heuristic_display = (
                    "Needs Improvement" if heuristic_result.label == "needs_improvement" else "Invalid"
                )
                results[i] = {
                    "original_remark": remarks[i],
                    "normalized_remark": normalized,
                    "classification": heuristic_label,
                    "display_label": heuristic_display,
                    "confidence": heuristic_confidence,
                    "reason_code": heuristic_result.code or "HEURISTIC_REJECTED",
                    "reason": heuristic_result.reason or "Failed structural quality check.",
                    "classified_by": ClassifierSource.RULE_ENGINE.value,
                    "suggestions": [],
                }
                continue

            ml_indices.append(i)
            ml_inputs.append(normalized)

        # Tier 3: Batched sentence-transformer scoring for remaining remarks
        if ml_inputs:
            batch_predictions = await asyncio.to_thread(
                self.semantic_scorer.classify_batch, ml_inputs, 64
            )
            for idx, (label, confidence, _) in zip(ml_indices, batch_predictions, strict=True):
                norm_text = normalized_list[idx]
                code, reason_text = self._semantic_reason(label, norm_text)
                display_label = (
                    "Valid" if label == ValidityLabel.VALID
                    else ("Needs Improvement" if label == ValidityLabel.NEEDS_IMPROVEMENT else "Invalid")
                )
                results[idx] = {
                    "original_remark": remarks[idx],
                    "normalized_remark": norm_text,
                    "classification": label,
                    "display_label": display_label,
                    "confidence": round(confidence, 4),
                    "reason_code": code,
                    "reason": reason_text,
                    "classified_by": ClassifierSource.ALL_MINILM_L6_V2.value,
                    "suggestions": [],
                }

        final_results = [r for r in results if r is not None]

        # Optional suggestions generation
        if generate_suggestions and final_results:
            for item in final_results:
                fields = await self._rewrite_fields(
                    item["original_remark"], item["classification"], item["reason"], item["reason_code"], True,
                )
                fields["suggestion_source"] = SuggestionSource(fields["suggestion_source"]).value
                item.update(fields)

        elapsed_ms = (time.perf_counter() - started) * 1000.0
        logger.info("Bulk validation completed: count=%d elapsed_ms=%.2f", total, elapsed_ms)
        return final_results

    @staticmethod
    def _semantic_reason(classification: ValidityLabel, remark: str) -> tuple[str, str]:
        word_count = len(remark.split())
        if classification == ValidityLabel.VALID:
            return (
                "SUFFICIENT_SALES_DETAIL",
                "The remark appears to contain meaningful customer or sales context with enough detail to be useful in the CRM.",
            )
        if classification == ValidityLabel.NEEDS_IMPROVEMENT:
            if word_count <= 5:
                return (
                    "VAGUE_OR_INCOMPLETE",
                    "The remark appears sales-related, but it is too vague to clearly capture the customer response, outcome, or next action.",
                )
            return (
                "INCOMPLETE_SALES_DETAIL",
                "The remark contains useful sales context but would benefit from clearer outcome, customer response, requirement, or next-action detail.",
            )
        return (
            "LOW_USEFUL_SALES_INFORMATION",
            "The remark does not appear to provide enough meaningful customer or sales information for reliable CRM use.",
        )

    def _log_result(
        self,
        request_id: str,
        classification: ValidityLabel,
        source: ClassifierSource,
        processing_ms: float,
        normalized_remark: str,
    ) -> None:
        extra = f" remark={normalized_remark!r}" if self.settings.log_remark_text else ""
        logger.info(
            "validation request_id=%s classification=%s source=%s processing_ms=%.2f%s",
            request_id,
            classification.value,
            source.value,
            processing_ms,
            extra,
        )
