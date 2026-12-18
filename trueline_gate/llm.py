"""One client for any OpenAI-compatible endpoint, local by default.

The zero-cost rule means the default endpoint is a model running on the same
machine: llama-server or ollama, both of which expose /v1/chat/completions.
Nothing in this file contacts a paid service, and no API key is required when
the endpoint is local.

    llama-server -m models/gemma-4-e2b-q4.gguf -c 8192 -t 2 --port 8080
    export TRUELINE_LLM_URL=http://127.0.0.1:8080/v1
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

BASE_URL = os.environ.get("TRUELINE_LLM_URL", "http://127.0.0.1:8080/v1")
MODEL = os.environ.get("VERBATIM_LLM_MODEL", "local")
TIMEOUT = int(os.environ.get("VERBATIM_LLM_TIMEOUT", "300"))


class LLMError(RuntimeError):
    pass


def chat(messages: list[dict], temperature: float = 0.0, max_tokens: int = 400,
         retries: int = 2) -> str:
    body = json.dumps({
        "model": MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }).encode()
    last = None
    for attempt in range(retries + 1):
        req = urllib.request.Request(
            f"{BASE_URL}/chat/completions",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                data = json.loads(r.read().decode())
            return data["choices"][0]["message"]["content"]
        except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError) as exc:
            last = exc
            time.sleep(2 * (attempt + 1))
    raise LLMError(f"local model unreachable at {BASE_URL}: {last}. "
                   "Start llama-server or ollama, or set TRUELINE_LLM_URL.")


def available() -> bool:
    try:
        req = urllib.request.Request(f"{BASE_URL}/models", method="GET")
        with urllib.request.urlopen(req, timeout=3) as r:
            return r.status == 200
    except Exception:
        return False
