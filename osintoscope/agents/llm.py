"""Optional local language model (Ollama). Off by default; only talks to this computer.

The model may only reword facts the rule-based agents already produced. It never decides
anything, and if it is missing or slow the report is built without it.
"""

from __future__ import annotations

import json
import urllib.request
from collections.abc import Callable

LOOPBACK = ("127.0.0.1", "localhost", "[::1]")


def ollama_narrator(
    model: str = "llama3.2", host: str = "127.0.0.1:11434", timeout: float = 60.0
) -> Callable[[str], str | None]:
    if host.split(":")[0] not in LOOPBACK and not host.startswith("[::1]"):
        raise ValueError("the optional model must run on this computer (127.0.0.1)")
    url = f"http://{host}/api/generate"

    def narrate(prompt: str) -> str | None:
        body = json.dumps({"model": model, "prompt": prompt, "stream": False}).encode()
        request = urllib.request.Request(
            url, data=body, headers={"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                text = json.loads(response.read()).get("response", "")
        except (OSError, ValueError):
            return None
        return text.strip() or None

    return narrate
