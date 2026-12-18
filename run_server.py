"""
Standalone server launcher for CRM Remark Quality Validator.
Used as the entry point for running directly or building the Windows executable.
"""
import argparse
import os
import sys
import threading
import time
import webbrowser
from pathlib import Path

# Ensure application root directory is in sys.path
app_dir = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
if str(app_dir) not in sys.path:
    sys.path.insert(0, str(app_dir))

import uvicorn
from app.config import get_settings


def open_browser_delayed(url: str, delay: float = 1.5) -> None:
    def _open():
        time.sleep(delay)
        try:
            webbrowser.open(url)
        except Exception:
            pass
    threading.Thread(target=_open, daemon=True).start()


def main():
    parser = argparse.ArgumentParser(description="CRM Remark Quality Validator Server")
    parser.add_argument("--host", default=None, help="Host to bind (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=None, help="Port to bind (default: 8027)")
    parser.add_argument("--no-browser", action="store_true", help="Do not open browser automatically")
    args = parser.parse_args()

    settings = get_settings()
    host = args.host or settings.host
    port = args.port or settings.port

    url = f"http://{host}:{port}"
    docs_url = f"{url}/docs"

    print("=" * 66)
    print(f"  {settings.app_name} (v{settings.app_version})")
    print("=" * 66)
    print(f"  * Web UI   : {url}")
    print(f"  * API Docs : {docs_url}")
    print(f"  * Health   : {url}/api/v1/health")
    print("-" * 66)
    print(f"  Server running on port {port}. Press Ctrl+C to stop.")
    print("=" * 66)

    if not args.no_browser:
        open_browser_delayed(url)

    from app.main import app

    uvicorn.run(
        app,
        host=host,
        port=port,
        workers=1,
        log_level=settings.log_level.lower(),
    )


if __name__ == "__main__":
    main()
