from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from huggingface_hub import snapshot_download  # noqa: E402

from app.config import get_settings  # noqa: E402


def download_model(model_id: str, target: Path, force: bool) -> int:
    config_file = target / "config.json"
    if config_file.exists() and not force:
        print(f"  Already exists: {target}")
        print("  Use --force to re-download.")
        return 0

    target.mkdir(parents=True, exist_ok=True)
    print(f"  Downloading : {model_id}")
    print(f"  Target      : {target}")

    snapshot_download(repo_id=model_id, local_dir=str(target))

    if not config_file.exists():
        print(f"  ERROR: download completed but config.json not found in {target}", file=sys.stderr)
        return 1

    print(f"  Done: {target}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Download required models to the local models/ folder."
    )
    parser.add_argument("--force", action="store_true", help="Re-download even if model already exists.")
    parser.add_argument(
        "--model",
        choices=["all", "semantic", "deberta"],
        default="all",
        help="Which model to download (default: all).",
    )
    args = parser.parse_args()

    settings = get_settings()
    errors = 0

    # ── Sentence-Transformer scorer (primary, ~80 MB) ─────────────────────────
    if args.model in ("all", "semantic"):
        print("\n[1/2] Sentence-Transformer scorer (all-MiniLM-L6-v2)")
        sem_target = (
            (ROOT / settings.semantic_model_path).resolve()
            if not settings.semantic_model_path.is_absolute()
            else settings.semantic_model_path
        )
        errors += download_model(settings.semantic_model_id, sem_target, args.force)

    # ── DeBERTa zero-shot fallback (~278 MB) ──────────────────────────────────
    if args.model in ("all", "deberta"):
        print("\n[2/2] DeBERTa zero-shot fallback (deberta-v3-xsmall-zeroshot-v1.1-all-33)")
        deb_target = (
            (ROOT / settings.model_path).resolve()
            if not settings.model_path.is_absolute()
            else settings.model_path
        )
        errors += download_model(settings.model_id, deb_target, args.force)

    if errors:
        print("\nSome downloads failed. Check the output above.", file=sys.stderr)
        return 1

    print("\nAll models downloaded successfully.")
    print("Next step: restart the server with start.bat (Windows) or ./start.sh (Linux/macOS).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
