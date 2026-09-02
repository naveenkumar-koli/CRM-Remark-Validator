from __future__ import annotations

import asyncio
import csv
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import get_settings  # noqa: E402
from app.models.schemas import ValidityLabel  # noqa: E402
from app.services.classifier import ZeroShotRemarkClassifier  # noqa: E402
from app.services.rule_engine import RuleEngine  # noqa: E402
from app.services.suggestion_service import SuggestionService  # noqa: E402
from app.services.validation_service import ValidationService  # noqa: E402

LABELS = ["VALID", "NEEDS_IMPROVEMENT", "INVALID"]


def safe_div(a: int, b: int) -> float:
    return a / b if b else 0.0


async def run() -> int:
    path = ROOT / "sample_data" / "poc_examples.csv"
    settings = get_settings()
    service = ValidationService(
        settings=settings,
        rule_engine=RuleEngine(),
        classifier=ZeroShotRemarkClassifier(settings),
        suggestion_service=SuggestionService(settings),
    )

    rows: list[tuple[str, str]] = []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            rows.append((row["remark"], row["expected_label"]))

    matrix: dict[str, dict[str, int]] = {label: {pred: 0 for pred in LABELS} for label in LABELS}
    correct = 0

    for index, (remark, expected) in enumerate(rows, start=1):
        result = await service.validate(remark, generate_suggestions=False, request_id=f"eval-{index}")
        predicted = result.classification.value
        matrix[expected][predicted] += 1
        correct += int(expected == predicted)
        print(f"{index:02d}. expected={expected:18s} predicted={predicted:18s} score={result.confidence:.3f} | {remark}")

    print("\nIMPORTANT: This sample file is synthetic POC data, not a production accuracy benchmark.\n")
    print(f"Samples : {len(rows)}")
    print(f"Accuracy: {safe_div(correct, len(rows)):.3f}\n")

    print("Per-class metrics")
    for label in LABELS:
        tp = matrix[label][label]
        fp = sum(matrix[actual][label] for actual in LABELS if actual != label)
        fn = sum(matrix[label][pred] for pred in LABELS if pred != label)
        precision = safe_div(tp, tp + fp)
        recall = safe_div(tp, tp + fn)
        f1 = safe_div(2 * precision * recall, precision + recall)
        print(f"{label:18s} precision={precision:.3f} recall={recall:.3f} f1={f1:.3f}")

    print("\nConfusion matrix (rows=true, columns=predicted)")
    print(" " * 20 + " ".join(f"{label[:7]:>8s}" for label in LABELS))
    for actual in LABELS:
        values = " ".join(f"{matrix[actual][pred]:8d}" for pred in LABELS)
        print(f"{actual:20s}{values}")

    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(run()))
