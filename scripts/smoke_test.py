from __future__ import annotations

import json
import urllib.request

BASE_URL = "http://127.0.0.1:8000"


def get_json(path: str) -> dict:
    with urllib.request.urlopen(f"{BASE_URL}{path}", timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


def post_json(path: str, payload: dict) -> dict:
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        f"{BASE_URL}{path}",
        data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))


def main() -> None:
    print("Health:")
    print(json.dumps(get_json("/api/v1/health"), indent=2))

    print("\nRule-engine validation:")
    print(json.dumps(post_json("/api/v1/validate", {"remark": "----", "generate_suggestions": False}), indent=2))

    print("\nSemantic validation (requires model):")
    print(
        json.dumps(
            post_json(
                "/api/v1/validate",
                {"remark": "Customer reviewed pricing and requested a revised proposal.", "generate_suggestions": False},
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
