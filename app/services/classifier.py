from __future__ import annotations

import logging
import os
import threading
from pathlib import Path
from typing import Any

from app.config import Settings
from app.models.schemas import ScoreBreakdown, ValidityLabel

logger = logging.getLogger(__name__)


class ModelUnavailableError(RuntimeError):
    pass


class ZeroShotRemarkClassifier:
    """Lazy-loaded zero-shot DeBERTa classifier.

    The POC uses descriptive candidate labels because the model has not been trained
    on the project's internal VALID / NEEDS_IMPROVEMENT / INVALID label names.
    """

    _CANDIDATE_DESCRIPTIONS: dict[ValidityLabel, str] = {
        ValidityLabel.VALID: (
            "meaningful and sufficiently detailed, with clear customer or sales context, "
            "an outcome, requirement, decision, or actionable next step"
        ),
        ValidityLabel.NEEDS_IMPROVEMENT: (
            "sales-related and useful, but vague or incomplete and needing more detail "
            "about the customer interaction, outcome, requirement, or next action"
        ),
        ValidityLabel.INVALID: (
            "unusable as a CRM sales note because it is meaningless, irrelevant, placeholder, "
            "administrative, or lacks useful customer and sales information"
        ),
    }

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._pipeline: Any | None = None
        self._load_lock = threading.Lock()
        self._infer_lock = threading.Lock()
        self._loaded_source: str | None = None
        self._load_error: str | None = None
        os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

    @property
    def model_path(self) -> Path:
        configured = Path(self.settings.model_path).expanduser()
        if configured.is_absolute():
            return configured.resolve()
        project_root = Path(__file__).resolve().parents[2]
        return (project_root / configured).resolve()

    def status(self) -> dict[str, object]:
        if self._pipeline is not None:
            return {
                "ready": True,
                "source": self._loaded_source,
                "message": "Zero-shot DeBERTa model is loaded and ready.",
            }

        if self._load_error:
            return {
                "ready": False,
                "source": None,
                "message": f"Model failed to load: {self._load_error}",
            }

        if self._local_model_exists():
            return {
                "ready": True,
                "source": str(self.model_path),
                "message": "Local model files are available and will load on first semantic validation.",
            }

        if self.settings.model_auto_download:
            return {
                "ready": True,
                "source": self.settings.model_id,
                "message": "Auto-download is enabled; the model will download/load on first semantic validation.",
            }

        return {
            "ready": False,
            "source": None,
            "message": (
                "Local model is not installed. Run: python scripts/download_model.py "
                "or set MODEL_AUTO_DOWNLOAD=true."
            ),
        }

    def ensure_loaded(self) -> None:
        if self._pipeline is not None:
            return

        with self._load_lock:
            if self._pipeline is not None:
                return

            try:
                source = self._resolve_model_source()
                logger.info("Loading zero-shot classifier from %s", source)

                import torch
                from transformers import pipeline

                if self.settings.model_cpu_threads > 0:
                    torch.set_num_threads(self.settings.model_cpu_threads)

                device = -1
                if self.settings.model_device.casefold() != "cpu" and torch.cuda.is_available():
                    device = 0

                classifier = pipeline(
                    task="zero-shot-classification",
                    model=source,
                    tokenizer=source,
                    device=device,
                )
                if hasattr(classifier, "tokenizer"):
                    classifier.tokenizer.model_max_length = self.settings.model_max_length

                self._pipeline = classifier
                self._loaded_source = source
                self._load_error = None
                logger.info("Zero-shot classifier loaded successfully")
            except Exception as exc:  # surfaced as a controlled 503 by the API layer
                self._load_error = str(exc)
                logger.exception("Unable to load zero-shot classifier")
                raise ModelUnavailableError(self._friendly_load_error(exc)) from exc

    def classify(self, remark: str) -> tuple[ValidityLabel, float, ScoreBreakdown]:
        self.ensure_loaded()
        assert self._pipeline is not None

        labels = list(self._CANDIDATE_DESCRIPTIONS.values())
        description_to_label = {description: label for label, description in self._CANDIDATE_DESCRIPTIONS.items()}

        with self._infer_lock:
            result = self._pipeline(
                remark,
                candidate_labels=labels,
                hypothesis_template="This CRM sales remark is {}.",
                multi_label=False,
            )

        score_map: dict[ValidityLabel, float] = {
            description_to_label[description]: float(score)
            for description, score in zip(result["labels"], result["scores"], strict=True)
        }
        predicted = max(score_map, key=score_map.get)
        confidence = score_map[predicted]

        breakdown = ScoreBreakdown(
            valid=score_map.get(ValidityLabel.VALID, 0.0),
            needs_improvement=score_map.get(ValidityLabel.NEEDS_IMPROVEMENT, 0.0),
            invalid=score_map.get(ValidityLabel.INVALID, 0.0),
        )
        return predicted, confidence, breakdown

    def classify_batch(
        self, remarks: list[str], batch_size: int = 32
    ) -> list[tuple[ValidityLabel, float, ScoreBreakdown]]:
        if not remarks:
            return []

        self.ensure_loaded()
        assert self._pipeline is not None

        labels = list(self._CANDIDATE_DESCRIPTIONS.values())
        description_to_label = {description: label for label, description in self._CANDIDATE_DESCRIPTIONS.items()}

        with self._infer_lock:
            results = self._pipeline(
                remarks,
                candidate_labels=labels,
                hypothesis_template="This CRM sales remark is {}.",
                multi_label=False,
                batch_size=batch_size,
            )

        if isinstance(results, dict):
            results = [results]

        output: list[tuple[ValidityLabel, float, ScoreBreakdown]] = []
        for result in results:
            score_map: dict[ValidityLabel, float] = {
                description_to_label[description]: float(score)
                for description, score in zip(result["labels"], result["scores"], strict=True)
            }
            predicted = max(score_map, key=score_map.get)
            confidence = score_map[predicted]

            breakdown = ScoreBreakdown(
                valid=score_map.get(ValidityLabel.VALID, 0.0),
                needs_improvement=score_map.get(ValidityLabel.NEEDS_IMPROVEMENT, 0.0),
                invalid=score_map.get(ValidityLabel.INVALID, 0.0),
            )
            output.append((predicted, confidence, breakdown))

        return output

    def _resolve_model_source(self) -> str:
        if self._local_model_exists():
            return str(self.model_path)
        if self.settings.model_auto_download:
            return self.settings.model_id
        raise ModelUnavailableError(
            "Zero-shot model is not installed. Run 'python scripts/download_model.py' from the project root."
        )

    def _local_model_exists(self) -> bool:
        return self.model_path.is_dir() and (self.model_path / "config.json").is_file()

    @staticmethod
    def _friendly_load_error(exc: Exception) -> str:
        if isinstance(exc, ModelUnavailableError):
            return str(exc)
        return f"The classifier could not be loaded: {exc}"
