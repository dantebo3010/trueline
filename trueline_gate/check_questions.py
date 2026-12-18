"""Validate the question set before any run.

Refuses rather than warns: a half-filled eval that runs quietly produces numbers
nobody should trust.
"""
from __future__ import annotations
import argparse, json, sys
from collections import Counter
from pathlib import Path

from .eval import parse_questions

EXPECTED = {"pinpoint": 16, "current_belief": 14, "superseded": 12,
            "aggregation": 12, "multi_hop": 12, "unanswerable": 14}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--questions", default="evals/questions.yaml")
    ap.add_argument("--corpus", default="corpus")
    a = ap.parse_args()
    qs = parse_questions(Path(a.questions))
    problems = []

    fams = Counter(q.get("family") for q in qs)
    for fam, want in EXPECTED.items():
        if fams.get(fam, 0) != want:
            problems.append(f"family {fam}: {fams.get(fam, 0)} questions, expected {want}")
    if len(qs) != 80:
        problems.append(f"{len(qs)} questions in total, expected 80")

    known = set()
    cpath = Path(a.corpus) / "documents.jsonl"
    if cpath.exists():
        known = {json.loads(l)["id"] for l in cpath.open(encoding="utf-8") if l.strip()}

    for q in qs:
        if not q.get("question", "").strip():
            problems.append(f"{q['id']}: empty question")
            continue
        if q.get("family") == "unanswerable":
            if q.get("answerable") is not False:
                problems.append(f"{q['id']}: unanswerable family but answerable is not false")
        else:
            if not q.get("sources"):
                problems.append(f"{q['id']}: no sources")
            if q.get("answerable") is False:
                problems.append(f"{q['id']}: marked unanswerable outside the unanswerable family")
        for s in q.get("sources", []):
            if known and s not in known:
                problems.append(f"{q['id']}: source {s} not in the corpus")

    filled = sum(1 for q in qs if q.get("question", "").strip())
    print(f"{filled}/80 filled, {len(qs)} slots, families: {dict(fams)}")
    if problems:
        print(f"\n{len(problems)} problem(s):")
        for p in problems[:40]:
            print(" -", p)
        sys.exit(1)
    print("question set is valid; freeze the last 30 ids as the test split")


if __name__ == "__main__":
    main()
