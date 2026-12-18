from __future__ import annotations

import json
import logging
import re
from collections import OrderedDict
from hashlib import sha256
from threading import Event, Lock
from time import monotonic

from app.config import Settings
from app.models.schemas import SuggestionPayload, SuggestionSource, ValidityLabel
from app.services.local_llm_service import LocalLLMService
from app.services.remark_editor import (
    REWRITE_PROMPT, PreparedRemark, as_paragraph, candidates_for_verification, close_rewrites,
    copyedits, distinct_rewrites, grounded_rewrites, prepare_rewrite, rewrite_section, select_rewrite_pair,
    status_fragment_rewrites, topic_rewrites, unsupported_language, verification_text,
)
from app.services.rewrite_verifier import RewriteVerifier

logger = logging.getLogger(__name__)
_CACHE_ENTRIES = 128
_CACHE_SECONDS = 300
_HEADING_STYLE = re.compile(r"(?:^|[.!?] )[^:.;!?]{1,45}:\s")
_SENTIMENT_EDITS = {
    "good": ["Positive assessment.", "Favorable impression."],
    "bad": ["Negative assessment.", "Unfavorable impression."],
}

class SuggestionService:
    """Select two distinct, source-grounded rewrites for a remark."""

    def __init__(self, settings: Settings, local_llm_service: LocalLLMService | None = None) -> None:
        self.settings = settings
        self._openai_client = None
        self._local_llm = local_llm_service
        self._verifier = RewriteVerifier(settings)
        self._cache: OrderedDict[tuple[bytes, str], tuple[float, tuple[str, ...], SuggestionSource]] = OrderedDict()
        self._cache_lock = Lock()

    @property
    def configured(self) -> bool:
        """True if any non-fallback suggestion source is available."""
        local_ok = (
            self._local_llm is not None
            and self.settings.local_llm_enabled
            and self._local_llm.available
        )
        gpt_ok = bool(not self.settings.local_llm_enabled and self.settings.openai_api_key)
        return local_ok or gpt_ok

    def generate(
        self,
        remark: str,
        classification: ValidityLabel,
        reason: str,
        enabled_for_request: bool = True,
        *,
        reason_code: str = "",
        cancelled: Event | None = None,
        prepared: PreparedRemark | None = None,
    ) -> tuple[list[str], SuggestionSource]:
        if not enabled_for_request or not self.settings.enable_gpt_suggestions:
            return [], SuggestionSource.DISABLED
        key = self._cache_key(remark, reason_code)
        cached = self._cached(key)
        if cached is not None:
            return cached
        if prepared is None:
            prepared = prepare_rewrite(remark, reason_code)
        suggestions, source = self._generate(prepared, cancelled)
        if (len(suggestions) == 2 and (cancelled is None or not cancelled.is_set())
                and source in {SuggestionSource.LOCAL_LLM, SuggestionSource.GPT_4O, SuggestionSource.FALLBACK}):
            with self._cache_lock:
                self._cache[key] = (monotonic() + _CACHE_SECONDS, tuple(suggestions), source)
                self._cache.move_to_end(key)
                if len(self._cache) > _CACHE_ENTRIES:
                    self._cache.popitem(last=False)
        return suggestions, source

    @staticmethod
    def _cache_key(remark: str, reason_code: str) -> tuple[bytes, str]:
        return sha256(remark.encode("utf-8", errors="surrogatepass")).digest(), reason_code

    def _cached(self, key: tuple[bytes, str]) -> tuple[list[str], SuggestionSource] | None:
        with self._cache_lock:
            entry = self._cache.get(key)
            if entry is None:
                return None
            expires, suggestions, source = entry
            if expires <= monotonic():
                del self._cache[key]
                return None
            self._cache.move_to_end(key)
            return list(suggestions), source

    def _candidate_edits(self, text: str) -> list[str]:
        max_chars = self.settings.max_remark_chars
        status = _SENTIMENT_EDITS.get(text.casefold().rstrip(".!")) or status_fragment_rewrites(text)
        candidates = [*status, *copyedits(text), *topic_rewrites(text)]
        if len(text) == max_chars and not text.endswith("."):
            candidates = [edit[:-1] if len(edit) == max_chars + 1 and edit.endswith(".") else edit
                          for edit in candidates]
        return candidates

    def _generate(
        self,
        prepared: PreparedRemark,
        cancelled: Event | None,
    ) -> tuple[list[str], SuggestionSource]:
        text = prepared.text
        if not text:
            return [], SuggestionSource.CLARIFICATION
        remark = text
        max_chars = self.settings.max_remark_chars
        if len(prepared.parts) > 1:
            options = [
                distinct_rewrites(part, [edit for edit in self._candidate_edits(part)
                                         if ":" in part or not _HEADING_STYLE.search(edit)], max_chars)
                for part in prepared.parts
            ]
            candidates = [
                as_paragraph([edits[min(index, len(edits) - 1)] if edits else part
                              for part, edits in zip(prepared.parts, options, strict=True)])
                for index in range(2)
            ]
            pair = select_rewrite_pair(text, candidates, max_chars)
            if len(pair) == 2 and all(options):
                return pair, SuggestionSource.FALLBACK
        else:
            candidates = self._candidate_edits(text)
        edits = distinct_rewrites(remark, candidates, max_chars)

        def continue_generation() -> bool:
            return cancelled is None or not cancelled.is_set()

        if (
            self._local_llm is not None
            and self.settings.local_llm_enabled
            and self._local_llm.available
            and continue_generation()
        ):
            model_edits: list[str] = []
            combined: list[str] = []
            try:
                generated = self._local_llm.generate_suggestions(text)
                drafts = generated.copy()
                reference_text = verification_text(text)
                phrased_edits = [
                    edit for edit in edits if distinct_rewrites(reference_text, [verification_text(edit)], max_chars)
                ]
                model_edits = self._accept_model_edits(remark, text, candidates, generated)
                model_pair = select_rewrite_pair(remark, model_edits, max_chars)
                if len(model_pair) == 2:
                    return model_pair, SuggestionSource.LOCAL_LLM
                combined = select_rewrite_pair(remark, [*model_edits, *phrased_edits], max_chars)
                retry = getattr(self._local_llm, "retry_suggestions", None)
                complete = getattr(self._local_llm, "complete_suggestion", None)
                if len(combined) == 1 and complete is not None and continue_generation():
                    alternatives = complete(text, combined[0])
                    drafts.extend(alternatives)
                    model_edits.extend(self._accept_model_edits(remark, text, candidates, alternatives))
                    combined = select_rewrite_pair(remark, [*combined, *model_edits], max_chars)
                elif len(combined) < 2 and retry is not None and continue_generation():
                    left, section, right = rewrite_section(text) if not combined else ("", text, "")
                    alternatives = retry(section, combined)
                    drafts.extend(f"{left}{item}{right}" for item in alternatives)
                    if section == text:
                        allowed = self._accept_model_edits(remark, text, candidates, alternatives)
                    else:
                        allowed = self._accept_model_edits(section, section, copyedits(section), alternatives)
                    model_edits.extend(f"{left}{item}{right}" for item in allowed)
                    combined = select_rewrite_pair(remark, [*model_edits, *phrased_edits], max_chars)
                review = getattr(self._local_llm, "review_suggestions", None)
                if len(combined) < 2 and review is not None and continue_generation():
                    pending = close_rewrites(text, distinct_rewrites(remark, drafts, max_chars))
                    pending = [draft for draft in pending if draft not in combined][:4 if len(text) <= 500 else 2]
                    model_edits.extend(review(text, pending))
                    combined = select_rewrite_pair(remark, [*combined, *model_edits], max_chars)
                alternate = getattr(self._local_llm, "alternate_suggestions", None)
                if len(combined) < 2 and alternate is not None and continue_generation():
                    reference = combined[0] if combined else text
                    alternatives = complete(text, combined[0], alternate=True) if combined and complete is not None else (
                        alternate(reference, [text] if combined else [])
                    )
                    model_edits.extend(self._accept_model_edits(remark, text, candidates, alternatives))
                    combined = select_rewrite_pair(remark, [*combined, *model_edits], max_chars)
                    if len(combined) < 2 and review is not None and continue_generation():
                        pending = close_rewrites(text, distinct_rewrites(remark, alternatives, max_chars))
                        model_edits.extend(review(text, [draft for draft in pending if draft not in combined]))
                        combined = select_rewrite_pair(remark, [*combined, *model_edits], max_chars)
                if len(combined) == 1 and combined[0] in model_edits and continue_generation():
                    alternatives = distinct_rewrites(combined[0], copyedits(combined[0]), max_chars)
                    model_edits.extend(self._accept_model_edits(remark, text, candidates, alternatives))
            except Exception:
                logger.warning("Local GGUF rewrite unavailable; using local copy edits")
            pair = select_rewrite_pair(remark, [*combined, *model_edits, *edits], max_chars)
            if any(edit in model_edits for edit in pair):
                return pair, SuggestionSource.LOCAL_LLM

        if not self.settings.local_llm_enabled and self.settings.openai_api_key and continue_generation():
            try:
                client = self._get_openai_client()
                response = client.responses.parse(
                    model=self.settings.openai_model,
                    input=[
                        {"role": "system", "content": REWRITE_PROMPT},
                        {
                            "role": "user",
                            "content": json.dumps({"remark": text}, ensure_ascii=False),
                        },
                    ],
                    text_format=SuggestionPayload,
                )
                parsed = response.output_parsed
                if parsed is None:
                    raise RuntimeError("OpenAI returned no structured suggestion payload.")
                model_edits = self._accept_model_edits(remark, text, candidates, parsed.suggestions)
                pair = select_rewrite_pair(remark, [*model_edits, *edits], max_chars)
                if any(edit in model_edits for edit in pair):
                    return pair, SuggestionSource.GPT_4O
            except Exception:
                logger.exception("GPT-4o suggestion failed; using static fallback")

        fallback = select_rewrite_pair(remark, edits, max_chars)
        if fallback:
            return fallback, SuggestionSource.FALLBACK
        return [], SuggestionSource.CLARIFICATION

    def _accept_model_edits(
        self, remark: str, text: str, candidates: list[str], generated: list[str],
    ) -> list[str]:
        max_chars = self.settings.max_remark_chars
        generated = [" ".join(item.split()) for item in generated]
        generated = [item for item in generated if not unsupported_language(item)
                     and (":" in text or not _HEADING_STYLE.search(item))]
        approved = grounded_rewrites(text, generated, candidates)
        novel = [item for item in candidates_for_verification(text, generated) if item not in approved]
        verified = self._verifier.equivalent(verification_text(text), novel)
        accepted = set(approved) | set(verified)
        ranked = [item for item in generated if item.strip() in accepted]
        return distinct_rewrites(remark, [*ranked, *approved, *verified], max_chars)

    def _get_openai_client(self):
        if self._openai_client is None:
            from openai import OpenAI
            self._openai_client = OpenAI(
                api_key=self.settings.openai_api_key,
                timeout=self.settings.openai_timeout_seconds,
                max_retries=self.settings.openai_max_retries,
            )
        return self._openai_client
