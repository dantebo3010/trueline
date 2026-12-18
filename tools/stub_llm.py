"""A stand-in for the local model, so the harness runs with no download.

It speaks the same OpenAI-compatible protocol as llama-server and answers
deterministically: it reads the question, issues one or two tool calls, then
answers with a citation. That makes the whole pipeline testable in CI, and it is
the fixture a contributor sees before spending two gigabytes on a model.

    python -m tools.stub_llm --port 8099 &
    export TRUELINE_LLM_URL=http://127.0.0.1:8099/v1
"""
from __future__ import annotations

import argparse
import json
import re
from http.server import BaseHTTPRequestHandler, HTTPServer

DOC = re.compile(r"\[(d[0-9a-f]{6,})\]")


def decide(messages: list[dict]) -> str:
    system = "\n".join(m["content"] for m in messages if m["role"] == "system")
    convo = "\n".join(m["content"] for m in messages if m["role"] != "system")
    has_search = "TOOL: search" in system
    if "You have tools" in system or "TOOL:" in convo:
        ids = DOC.findall(convo)
        question = re.search(r"Question: (.*)", convo)
        q = question.group(1) if question else "notes"
        if not ids:
            words = " ".join(re.findall(r"[a-zA-Z]{4,}", q)[:3])
            verb = "search" if has_search else "grep"
            return f"TOOL: {verb} {words.split()[0] if not has_search and words else words}"
        if "Observation:" in convo.split("Question:")[-1]:
            return f"FINAL: According to [{ids[0]}], that is what the notes say."
        return f"TOOL: cat {ids[0]}"
    ids = DOC.findall(convo)
    if not ids:
        return "NOT IN NOTES"
    return f"Yes: [{ids[0]}] says so, in their own words."


class Handler(BaseHTTPRequestHandler):
    def _send(self, payload: dict) -> None:
        body = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        self._send({"data": [{"id": "stub"}]})

    def do_POST(self) -> None:  # noqa: N802
        n = int(self.headers.get("Content-Length", "0"))
        req = json.loads(self.rfile.read(n) or b"{}")
        text = decide(req.get("messages", []))
        self._send({"choices": [{"message": {"role": "assistant", "content": text}}]})

    def log_message(self, *args) -> None:  # quiet
        return


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8099)
    a = ap.parse_args()
    print(f"stub model on http://127.0.0.1:{a.port}/v1")
    HTTPServer(("127.0.0.1", a.port), Handler).serve_forever()
