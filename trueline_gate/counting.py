"""Counting as a tool, not as retrieval.

The measured failure: aggregation questions score about 0.02 recall@5 on every arm,
and only 0.36 at k=200, because the answer is not a document to rank. It is a number
computed over a set. So compute it.

This is the smallest honest version of that rule: parse the question into a filter,
scan the whole corpus, return the count. No ranking, no top-k, no model.

    python -m trueline_gate.counting --corpus corpus-L1
"""
from __future__ import annotations

import argparse, json, re
from pathlib import Path

from .eval import parse_questions
from .retrieval import Corpus

MONTH = re.compile(r"how many notes did i write in (\d{4})-(\d{2})", re.I)
MENTION = re.compile(r"how many notes mention (.+?)\s*$", re.I)


def answer(corpus: Corpus, question: str) -> tuple[str | None, str]:
    m = MONTH.search(question)
    if m:
        ym = f"{m.group(1)}-{m.group(2)}"
        n = sum(1 for d in corpus.docs if (d.date or "").startswith(ym))
        return str(n), f"count of notes dated {ym}"
    m = MENTION.search(question)
    if m:
        term = m.group(1).strip().strip("?.").lower()
        n = sum(1 for d in corpus.docs if term in d.text.lower())
        return str(n), f"count of notes containing {term!r}"
    return None, "question is not a count this tool understands"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default="corpus-L1")
    ap.add_argument("--questions", default="evals/questions.yaml")
    a = ap.parse_args()
    qs = parse_questions(Path(a.questions))
    sp = Path("evals/sealed.json")
    if sp.exists():
        sealed = set(json.loads(sp.read_text())["ids"])
        qs = [q for q in qs if q["id"] not in sealed]
    agg = [q for q in qs if q["family"] == "aggregation"]
    corpus = Corpus(a.corpus)
    rows, exact = [], 0
    for q in agg:
        got, how = answer(corpus, q["question"])
        ok = got is not None and got == q.get("answer_notes", "").strip()
        exact += 1 if ok else 0
        rows.append({"id": q["id"], "question": q["question"], "expected": q.get("answer_notes"),
                     "got": got, "how": how, "exact": ok})
    res = {"questions": len(agg), "exact": exact,
           "exact_rate": round(exact / max(1, len(agg)), 3),
           "note": "compared against the same deterministic ground truth the retrieval arms are scored on",
           "rows": rows}
    Path("results").mkdir(exist_ok=True)
    Path("results/counting.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "rows"}, indent=2))
    for r in rows:
        print(f"  {r['id']} expected={r['expected']!r:6} got={r['got']!r:6} {'ok' if r['exact'] else 'MISS'}")


if __name__ == "__main__":
    main()
