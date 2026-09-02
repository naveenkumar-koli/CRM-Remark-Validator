from __future__ import annotations

import logging
import re
import threading
from pathlib import Path
from typing import Any

from app.config import Settings

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """You are a CRM documentation assistant. A salesperson has written a short or incomplete CRM remark. Rewrite it as two professional CRM notes written in THIRD PERSON from the salesperson perspective (e.g. "Customer confirmed...", "The client mentioned...", "Spoke with the contact...").

CRITICAL RULES:
Write from the salesperson perspective documenting what the customer said or did.
Preserve EVERY fact from the original remark. Do NOT add new facts, names, dates, or amounts.
Use [placeholder] only when a detail is missing from the original remark.
Do NOT write marketing copy, product pitches, or generic business advice.
Output ONLY two numbered sentences labeled 1. and 2., nothing else.

EXAMPLES:

Original: Uses SAP Erp
1. The customer confirmed they are currently using SAP ERP as their primary system.
2. Customer mentioned they have SAP ERP in place; further discussion needed on [integration needs or upgrade plans].

Original: discussed pricing with client
1. Spoke with the client and discussed pricing details; awaiting their decision on [next step].
2. The customer reviewed the pricing structure; customer to revert with feedback by [follow-up date].

Original: customer called, no answer
1. Called the customer regarding [topic]; no answer received; follow-up call scheduled for [follow-up date].
2. Attempted to reach the customer by phone but could not connect; will try again on [follow-up date].

Original: need to follow up
1. Follow-up required with the customer regarding [topic]; next contact planned for [follow-up date].
2. Pending follow-up with the customer on [topic]; salesperson to reconnect by [follow-up date].
"""


class LocalLLMService:
    """Loads a GGUF model via llama-cpp-python for local suggestion generation.

    Works fully offline — no API key required.
    Model: qwen2.5-3b-instruct-q4_k_m.gguf (~2 GB, 4-bit quantized)
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._llm: Any | None = None
        self._load_lock = threading.Lock()
        self._load_error: str | None = None

    @property
    def model_path(self) -> Path:
        configured = Path(self.settings.local_llm_path).expanduser()
        if configured.is_absolute():
            return configured
        project_root = Path(__file__).resolve().parents[2]
        return (project_root / configured).resolve()

    @property
    def available(self) -> bool:
        return self.model_path.is_file()

    def status(self) -> dict[str, object]:
        if self._llm is not None:
            return {"ready": True, "source": str(self.model_path), "message": "Local GGUF LLM loaded and ready."}
        if self._load_error:
            return {"ready": False, "source": None, "message": f"Local LLM failed to load: {self._load_error}"}
        if self.available:
            return {"ready": True, "source": str(self.model_path), "message": "GGUF model found; will load on first use."}
        return {"ready": False, "source": None, "message": f"GGUF model not found at: {self.model_path}"}

    def ensure_loaded(self) -> None:
        if self._llm is not None:
            return
        with self._load_lock:
            if self._llm is not None:
                return
            try:
                from llama_cpp import Llama  # type: ignore

                logger.info("Loading local GGUF model from %s", self.model_path)
                self._llm = Llama(
                    model_path=str(self.model_path),
                    n_ctx=1024,          # context window
                    n_threads=4,         # CPU threads
                    n_gpu_layers=0,      # CPU only
                    verbose=False,
                )
                self._load_error = None
                logger.info("Local GGUF model loaded successfully")
            except Exception as exc:
                self._load_error = str(exc)
                logger.exception("Failed to load local GGUF model")
                raise RuntimeError(f"Local GGUF LLM could not load: {exc}") from exc

    def generate_suggestions(self, remark: str, classification: str, reason: str) -> list[str]:
        """Generate two improved CRM remark suggestions using the local GGUF model."""
        self.ensure_loaded()
        assert self._llm is not None

        user_prompt = (
            f"Classification: {classification}\n"
            f"Classifier reason: {reason}\n"
            f"Original CRM remark: {remark}"
        )

        # Build chat messages in llama-cpp format
        messages = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ]

        try:
            response = self._llm.create_chat_completion(
                messages=messages,
                max_tokens=120,
                temperature=0.3,
                top_p=0.9,
                repeat_penalty=1.1,
            )
            raw_output = response["choices"][0]["message"]["content"].strip()
            return self._parse_suggestions(raw_output)
        except Exception as exc:
            logger.warning("Local LLM inference failed: %s", exc)
            return []

    @staticmethod
    def _parse_suggestions(raw: str) -> list[str]:
        """Extract exactly 2 clean suggestion sentences from the model output."""
        suggestions: list[str] = []

        # Try numbered lines: "1. ...", "2. ..."
        numbered = re.findall(r"^\s*[1-2][.)]\s*(.+)", raw, re.MULTILINE)
        for s in numbered:
            s = s.strip()
            if s:
                suggestions.append(s)

        # If not numbered, try splitting by newlines
        if len(suggestions) < 2:
            lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
            suggestions = lines[:2]

        # Clean up each suggestion
        cleaned: list[str] = []
        for s in suggestions[:2]:
            # Remove leading numbers/bullets
            s = re.sub(r"^[1-9][.)]\s*", "", s).strip()
            # Ensure ends with punctuation
            if s and not s.endswith((".", "!", "?")):
                s += "."
            if s:
                cleaned.append(s)

        return cleaned[:2]
