"""Check novel model rewrites against their source with the bundled NLI model."""

import logging
import re
from pathlib import Path
from threading import Lock

from app.config import Settings, get_app_dir

logger = logging.getLogger(__name__)
_SENTENCES = re.compile(r"\n+|(?<=[.!?।])(?<!\b[A-Z]\.)(?<!\bMr\.)(?<!\bMs\.)(?<!\bDr\.) +")

class RewriteVerifier:
    def __init__(self, settings: Settings) -> None:
        self._path = Path(settings.model_path).expanduser()
        self._lock = Lock()
        self._loaded = None
        self._failed = False

    def equivalent(self, source: str, candidates: list[str]) -> list[str]:
        """Require entailment in both directions. Never infer from truncated text."""
        if not candidates:
            return []
        with self._lock:
            if self._failed:
                return []
            try:
                return self._equivalent(source, candidates)
            except Exception as exc:
                self._failed = True
                logger.warning('Rewrite equivalence model unavailable (%s)', type(exc).__name__)
                return []

    def _equivalent(self, source: str, candidates: list[str]) -> list[str]:
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        if self._loaded is None:
            path = get_app_dir() / self._path
            if not (path / 'config.json').is_file():
                self._failed = True
                return []
            tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True)
            model = AutoModelForSequenceClassification.from_pretrained(path, local_files_only=True).eval()
            self._loaded = (tokenizer, model)

        tokenizer, model = self._loaded
        entailment = model.config.label2id.get('entailment')
        if entailment is None:
            return []
        limit = model.config.max_position_embeddings
        pairs, spans = [], []
        source_parts = _SENTENCES.split(source)
        for candidate in candidates:
            candidate_pairs = [(source, candidate)]
            if len(tokenizer.encode(source, candidate, verbose=False)) > limit:
                parts = _SENTENCES.split(candidate)
                if len(parts) != len(source_parts):
                    continue
                candidate_pairs = [(left, right) for left, right in zip(source_parts, parts, strict=True) if left != right]
                if any(len(tokenizer.encode(left, right, verbose=False)) > limit for left, right in candidate_pairs):
                    continue
            start = len(pairs)
            pairs.extend(candidate_pairs)
            pairs.extend((right, left) for left, right in candidate_pairs)
            spans.append((candidate, start, len(pairs)))
        if not pairs:
            return []
        inputs = tokenizer(*zip(*pairs, strict=True), padding=True, truncation=False, return_tensors='pt')
        with torch.inference_mode():
            scores = model(**inputs).logits.softmax(dim=-1)[:, entailment].tolist()
        return [candidate for candidate, start, end in spans if end > start and min(scores[start:end]) >= 0.90]
