"""Run every arm this machine can run, and print one table.

Arms needing an embedding model are skipped with a clear message if
sentence-transformers is not installed, so a bare checkout still produces the
BM25 row instead of an error.
"""
from __future__ import annotations
import argparse, json
from pathlib import Path

from .eval import parse_questions, run

# Arm A has no ranking, so retrieval metrics are meaningless for it: it is scored
# on answer quality only. It is listed here so the table shows it was not forgotten.
ARMS = [("B", "dense"), ("C", "bm25"), ("D", "hybrid"), ("E", "hybrid + rerank"),
        ("E+", "hybrid + rerank + recency")]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default="corpus")
    ap.add_argument("--questions", default="evals/questions.yaml")
    ap.add_argument("--k", type=int, default=10)
    ap.add_argument("--arms", default="BCDEE+")
    ap.add_argument("--limit", type=int, default=0, help="cap the number of questions, for the slow rerank arms")
    a = ap.parse_args()
    qs = parse_questions(Path(a.questions))
    sp = Path("evals/sealed.json")
    if sp.exists():
        sealed = set(json.loads(sp.read_text())["ids"])
        qs = [q for q in qs if q["id"] not in sealed]
    if a.limit:
        qs = qs[: a.limit]
    rows, payload = [], {}
    for arm, name in ARMS:
        if arm not in a.arms:
            continue
        try:
            res = run(Path(a.corpus), qs, arm, a.k)
        except ImportError as exc:
            rows.append((arm, name, "skipped: " + str(exc).split("\n")[0][:60], "", "", ""))
            continue
        except NotImplementedError as exc:
            rows.append((arm, name, "not yet: " + str(exc)[:60], "", "", ""))
            continue
        o = res["overall"]
        rows.append((arm, name, str(o["n"]), f"{o['recall@5']:.2f}", f"{o['mrr']:.2f}", f"{o['ndcg@10']:.2f}"))
        payload[arm] = res
    print("| arm | interface | n | recall@5 | MRR | nDCG@10 |")
    print("|---|---|---|---|---|---|")
    rows.append(("A", "full_context", "n/a", "-", "-", "-"))
    for r in sorted(rows):
        print("| " + " | ".join(r) + " |")
    out = Path("results/matrix.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"\nwritten: {out}")


if __name__ == "__main__":
    main()
