"""List document ids, so questions can name their sources.

    python -m trueline_gate.ids --corpus corpus
    python -m trueline_gate.ids --corpus corpus --grep arranged
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default="corpus")
    ap.add_argument("--grep", default=None, help="case-insensitive substring filter")
    a = ap.parse_args()
    path = Path(a.corpus) / "documents.jsonl"
    if not path.exists():
        sys.exit(f"no corpus at {path}; run `make ingest` first")
    rows = [json.loads(l) for l in path.open(encoding="utf-8") if l.strip()]
    for r in sorted(rows, key=lambda x: x.get("date") or "9999"):
        hay = f"{r['title']} {r['path']} {r['text'][:400]}"
        if a.grep and a.grep.lower() not in hay.lower():
            continue
        print(f"{r['id']}  {r.get('date') or '----------'}  {r['source']:<8}  {r['title'][:70]}")
