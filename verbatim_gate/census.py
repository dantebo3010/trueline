"""Corpus census: the numbers the whole experiment hangs on.

Answers, from the corpus itself:
  - how many documents, how many tokens
  - how far back the dates actually go, and how many are guesses
  - how much of the corpus is near-duplicate noise
  - how much is too short to retrieve on

Usage: python -m verbatim_gate.census --corpus corpus [--json out.json]
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

WORD = re.compile(r"\w+")

# Token estimate. cl100k is used when tiktoken is installed (exact for GPT-family
# tokenisers); otherwise words * 1.33, which lands within a few percent on English
# prose and is labelled as an estimate everywhere it is printed.
def counter():
    try:
        import tiktoken
        enc = tiktoken.get_encoding("cl100k_base")
        return (lambda t: len(enc.encode(t, disallowed_special=()))), "cl100k_base"
    except Exception:
        return (lambda t: int(len(WORD.findall(t)) * 1.33) + 1), "words*1.33 (estimate)"


def shingles(text: str, n: int = 5) -> set[str]:
    w = WORD.findall(text.lower())
    return {" ".join(w[i:i + n]) for i in range(max(0, len(w) - n + 1))}


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def load(corpus: Path) -> list[dict]:
    docs = []
    with (corpus / "documents.jsonl").open(encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                docs.append(json.loads(line))
    return docs


def run(corpus: Path) -> dict:
    docs = load(corpus)
    tok, tok_kind = counter()
    for d in docs:
        d["tokens"] = tok(d["text"])

    by_source = defaultdict(lambda: {"docs": 0, "tokens": 0, "chars": 0})
    for d in docs:
        s = by_source[d["source"]]
        s["docs"] += 1
        s["tokens"] += d["tokens"]
        s["chars"] += d["chars"]

    dates = sorted(d["date"] for d in docs if d.get("date"))
    conf = Counter(d["date_confidence"] for d in docs)
    short = [d for d in docs if d["tokens"] < 25]

    # Near-duplicate sweep: O(n^2) is fine at a few hundred docs, and the number
    # matters because duplicates inflate retrieval scores without adding evidence.
    sh = {d["id"]: shingles(d["text"]) for d in docs}
    dups = []
    ids = [d["id"] for d in docs]
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            j = jaccard(sh[a], sh[b])
            if j >= 0.6:
                dups.append({"a": a, "b": b, "jaccard": round(j, 3)})
    dups.sort(key=lambda x: -x["jaccard"])

    # Months covered, so the temporal families can be checked for balance.
    months = Counter(d["date"][:7] for d in docs if d.get("date"))

    total_tokens = sum(d["tokens"] for d in docs)
    return {
        "documents": len(docs),
        "tokens": total_tokens,
        "chars": sum(d["chars"] for d in docs),
        "token_counter": tok_kind,
        "by_source": {k: v for k, v in sorted(by_source.items(), key=lambda kv: -kv[1]["tokens"])},
        "date_range": {"first": dates[0] if dates else None, "last": dates[-1] if dates else None},
        "date_confidence": dict(conf),
        "months_covered": len(months),
        "sparse_months": [m for m, n in months.items() if n <= 1],
        "docs_under_25_tokens": len(short),
        "near_duplicate_pairs": len(dups),
        "top_duplicates": dups[:10],
        "avg_tokens_per_doc": round(total_tokens / len(docs), 1) if docs else 0,
        "context_windows": {
            "at_128k": round(total_tokens / 128_000, 2),
            "at_200k": round(total_tokens / 200_000, 2),
            "at_1m": round(total_tokens / 1_000_000, 3),
        },
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default="corpus")
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    rep = run(Path(a.corpus))
    if a.json:
        Path(a.json).write_text(json.dumps(rep, indent=2), encoding="utf-8")
    print(json.dumps(rep, indent=2))


if __name__ == "__main__":
    main()
