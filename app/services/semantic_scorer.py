from __future__ import annotations

import logging
import os
import threading
from pathlib import Path
from typing import Any

import numpy as np

from app.config import Settings
from app.models.schemas import ScoreBreakdown, ValidityLabel

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Anchor examples — curated CRM remarks used as reference embeddings
# ---------------------------------------------------------------------------

_VALID_ANCHORS: list[str] = [
    "Customer confirmed budget availability and asked to schedule a commercial discussion next week.",
    "Called Tim Austin, discussed ERP requirements and pricing. Customer will review the proposal and respond by Friday.",
    "Emailed the relevant documentation and sample files. Customer confirmed receipt and will share feedback by end of month.",
    "Discussed version upgrade requirements with the client. They will get back to us next week after internal review.",
    "Customer is evaluating Microsoft Dynamics 365 and expressed interest in customization capabilities. Scheduled a demo for next Tuesday.",
    "We had a detailed discovery call with the CTO. They are planning to migrate their legacy system and need a phased implementation.",
    "Sent the pricing proposal to the finance team. Customer asked for a breakdown of the licensing and implementation costs.",
    "Had a productive call with the IT manager. They confirmed the current ERP is reaching end-of-life and they need a replacement.",
    "Customer asked about integration with Salesforce. Shared our connector documentation and scheduled a technical call for Thursday.",
    "Followed up on the pilot program. Customer reported positive feedback from the warehouse team and wants to expand to 3 more sites.",
    "Spoke with Jane from procurement. She confirmed the budget is approved and they want to proceed with the contract by month-end.",
    "Customer reviewed the RFP and had questions about data migration. Addressed their concerns and sent a revised proposal.",
    "Discussed the customization requirements in detail. Customer needs automated invoice generation and multi-currency support.",
    "Customer confirmed they are not using an ERP yet and are open to a cloud-based solution. Scheduled a product walkthrough.",
    "Talked to the decision maker. They mentioned they have an inhouse support team for now but will reach out when they need external help.",
    "Talked to Robert, he confirmed he is the right person and asked us to send a proposal by Friday.",
    "Spoke with the IT manager, he confirmed he is the right point of contact and we should schedule a demo with his team.",
    "Called the contact person, he confirmed ownership of the account and asked us to send an email with the details.",
    "Reached out to the procurement lead. He confirmed they are evaluating vendors and asked us to submit our pricing by end of month.",
    "Talk to Robert, he told me he is the right person for this and asked to connect next week.",
]

_NEEDS_IMPROVEMENT_ANCHORS: list[str] = [
    "Discussed pricing with client.",
    "Called customer, they are interested but need more time.",
    "Sent email, waiting for response.",
    "Had a call, will follow up.",
    "Customer is looking for a solution.",
    "Spoke with the manager. They will check internally.",
    "Left a message for the contact person.",
    "Reached out to the customer via email.",
    "Customer asked for more information.",
    "Connected with the prospect, they are evaluating options.",
    "Jason to do a call back in an hour.",
    "They emailed us that they don't have any requirement right now.",
    "Talk to Robert, he told me he is the right person for this.",
    "They said they don't have any requirement at present.",
    "Customer said they have no requirement currently.",
    "They do not have any requirement right now.",
    "They said they have no active project at the moment.",
    "Sent proposal, awaiting reply.",
    "Shared pricing details with the customer.",
    "Called the prospect, left a message to call back.",
    "Had a brief conversation, they will revert.",
    "Meeting scheduled for next week.",
    # follow-up only remarks — too vague but sales-related → NEEDS_IMPROVEMENT
    "Need to follow up.",
    "Need to follow up with the customer.",
    "Follow up.",
    "Follow up required.",
    "Will follow up.",
    "Will follow up with the client.",
    "Need to followup.",
    "Followup needed.",
    "Follow-up pending.",
    "To follow up with customer.",
    "Follow up done.",
    "Follow up scheduled.",
    "Pending follow up.",
    "Callback required.",
    "Will call back.",
    "Call back later.",
    "Need to call back.",
    "To be followed up.",
]

_INVALID_ANCHORS: list[str] = [
    "allocation data",
    "no it dept or person",
    "hung up",
    "Jason hung up",
    "Philip hung up the call",
    "extension 339",
    "extension 353",
    "they hung up",
    "no answer",
    "voicemail",
    "no it dept",
    "no it department",
    "need to follow up",
    "follow up",
    "busy",
    "call dropped",
    "disconnected",
    "data moved",
    "reallocated",
    "no requirement",
    "no it person",
    "not interested",
    "no contact",
    "no dept",
    "asdfgh",
    "qwerty",
    "test",
    "dummy",
]

_ANCHOR_LABELS: list[tuple[list[str], ValidityLabel]] = [
    (_VALID_ANCHORS, ValidityLabel.VALID),
    (_NEEDS_IMPROVEMENT_ANCHORS, ValidityLabel.NEEDS_IMPROVEMENT),
    (_INVALID_ANCHORS, ValidityLabel.INVALID),
]


class SentenceTransformerScorer:
    """Semantic similarity classifier using sentence-transformers.

    Classifies remarks by cosine similarity to curated anchor examples.
    Much more accurate than zero-shot NLI for CRM quality assessment.
    Model: sentence-transformers/all-MiniLM-L6-v2 (~80 MB, ~50ms/remark on CPU)
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._model: Any | None = None
        self._anchor_embeddings: dict[ValidityLabel, Any] | None = None
        self._load_lock = threading.Lock()
        self._infer_lock = threading.Lock()
        self._loaded_source: str | None = None
        self._load_error: str | None = None
        os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

    @property
    def model_path(self) -> Path:
        configured = Path(self.settings.semantic_model_path).expanduser()
        if configured.is_absolute():
            return configured.resolve()
        project_root = Path(__file__).resolve().parents[2]
        return (project_root / configured).resolve()

    def status(self) -> dict[str, object]:
        if self._model is not None:
            return {
                "ready": True,
                "source": self._loaded_source,
                "message": "Sentence-Transformer scorer is loaded and ready.",
            }
        if self._load_error:
            return {
                "ready": False,
                "source": None,
                "message": f"Semantic scorer failed to load: {self._load_error}",
            }
        return {
            "ready": bool(self.model_path.is_dir()) or self.settings.model_auto_download,
            "source": str(self.model_path),
            "message": "Semantic scorer will load on first use.",
        }

    def ensure_loaded(self) -> None:
        if self._model is not None:
            return
        with self._load_lock:
            if self._model is not None:
                return
            try:
                from sentence_transformers import SentenceTransformer  # type: ignore

                source = (
                    str(self.model_path)
                    if self.model_path.is_dir()
                    else self.settings.semantic_model_id
                )
                logger.info("Loading sentence-transformer scorer from %s", source)
                model = SentenceTransformer(source)

                # Pre-compute anchor embeddings
                anchor_embs: dict[ValidityLabel, Any] = {}
                for anchors, label in _ANCHOR_LABELS:
                    embs = model.encode(anchors, convert_to_numpy=True, normalize_embeddings=True)
                    anchor_embs[label] = embs

                self._model = model
                self._anchor_embeddings = anchor_embs
                self._loaded_source = source
                self._load_error = None
                logger.info("Sentence-Transformer scorer loaded successfully from %s", source)
            except Exception as exc:
                self._load_error = str(exc)
                logger.exception("Unable to load sentence-transformer scorer")
                raise RuntimeError(f"Sentence-Transformer scorer could not load: {exc}") from exc

    def classify(self, remark: str) -> tuple[ValidityLabel, float, ScoreBreakdown]:
        self.ensure_loaded()
        assert self._model is not None
        assert self._anchor_embeddings is not None

        with self._infer_lock:
            remark_emb = self._model.encode(
                [remark], convert_to_numpy=True, normalize_embeddings=True
            )[0]

        return self._score(remark_emb)

    def classify_batch(
        self, remarks: list[str], batch_size: int = 64
    ) -> list[tuple[ValidityLabel, float, ScoreBreakdown]]:
        if not remarks:
            return []
        self.ensure_loaded()
        assert self._model is not None
        assert self._anchor_embeddings is not None

        with self._infer_lock:
            remark_embs = self._model.encode(
                remarks,
                convert_to_numpy=True,
                normalize_embeddings=True,
                batch_size=batch_size,
                show_progress_bar=False,
            )

        return [self._score(emb) for emb in remark_embs]

    def _score(self, remark_emb: Any) -> tuple[ValidityLabel, float, ScoreBreakdown]:
        """Compute mean cosine similarity to each label's anchor embeddings."""
        assert self._anchor_embeddings is not None
        scores: dict[ValidityLabel, float] = {}
        for label, anchor_embs in self._anchor_embeddings.items():
            # cosine similarity (embeddings are already L2-normalised)
            sims = anchor_embs @ remark_emb
            scores[label] = float(np.mean(sims))

        # Softmax to get calibrated probabilities
        vals = np.array([scores[ValidityLabel.VALID],
                         scores[ValidityLabel.NEEDS_IMPROVEMENT],
                         scores[ValidityLabel.INVALID]])
        # Temperature scaling (T=0.05) sharpens the distribution
        T = 0.05
        exp_vals = np.exp((vals - vals.max()) / T)
        probs = exp_vals / exp_vals.sum()

        prob_map = {
            ValidityLabel.VALID: float(probs[0]),
            ValidityLabel.NEEDS_IMPROVEMENT: float(probs[1]),
            ValidityLabel.INVALID: float(probs[2]),
        }
        predicted = max(prob_map, key=prob_map.get)  # type: ignore[arg-type]
        confidence = prob_map[predicted]

        breakdown = ScoreBreakdown(
            valid=prob_map[ValidityLabel.VALID],
            needs_improvement=prob_map[ValidityLabel.NEEDS_IMPROVEMENT],
            invalid=prob_map[ValidityLabel.INVALID],
        )
        return predicted, confidence, breakdown
