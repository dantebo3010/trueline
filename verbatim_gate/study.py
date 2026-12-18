"""The robustness study: chunking, k, routing, and a second corpus.

Every earlier number used whole documents, k=5, and one corpus. Those are three
convenient choices, and a rule that only holds under convenient choices is not a
rule. This file varies them.

    python -m verbatim_gate.study --corpus corpus-L1 --questions evals/questions.yaml --name A
"""
from __future__ import annotations

import argparse, json
from collections import defaultdict
from pathlib import Path

from .bm25 import BM25
from .counting import answer as count_answer
from .eval import parse_questions, recall_at, mrr, ndcg_at
from .retrieval import Corpus, chunks, search


def sealed_ids() -> set[str]:
    p = Path("evals/sealed.json")
    return set(json.loads(p.read_text())["ids"]) if p.exists() else set()


def bm25_chunked(corpus: Corpus, size: int) -> BM25:
    pairs = chunks(corpus, size)
    return BM25({f"{i}#{n}": t for n, (i, t) in enumerate(pairs)},
                ) if False else _BM25Chunks(pairs)


class _BM25Chunks:
    """BM25 over chunks, scored back to the parent document."""

    def __init__(self, pairs: list[tuple[str, str]]):
        self.parent = {f"c{n}": i for n, (i, _) in enumerate(pairs)}
        self.bm = BM25({f"c{n}": t for n, (_, t) in enumerate(pairs)})

    def search_docs(self, query: str, k: int, pool: int = 200) -> list[str]:
        out, seen = [], set()
        for key, _ in self.bm.search(query, pool):
            parent = self.parent[key]
            if parent in seen:
                continue
            seen.add(parent)
            out.append(parent)
            if len(out) >= k:
                break
        return out


def sweep_chunking(corpus: Corpus, questions: list[dict]) -> list[dict]:
    rows = []
    for size in (0, 160, 80):
        bm = _BM25Chunks([(d.id, d.text) for d in corpus.docs]) if size == 0 else _BM25Chunks(chunks(corpus, size))
        for k in (5, 10, 20):
            r5 = m = n = 0.0
            for q in questions:
                got = bm.search_docs(q["question"], k)
                gold = set(q["sources"])
                r5 += recall_at(got, gold, 5)
                m += mrr(got, gold)
                n += ndcg_at(got, gold, 10)
            c = len(questions)
            rows.append({"chunk_words": "whole doc" if size == 0 else size, "k": k,
                         "recall@5": round(r5 / c, 3), "mrr": round(m / c, 3), "ndcg@10": round(n / c, 3),
                         "chunks": sum(1 for _ in (chunks(corpus, size) if size else [(d.id, d.text) for d in corpus.docs]))})
    return rows


def router(corpus: Corpus, questions: list[dict]) -> dict:
    """Counting to the tool, everything else to hybrid. No model, one if-statement."""
    fam = defaultdict(lambda: {"n": 0, "hit": 0.0})
    for q in questions:
        f = fam[q["family"]]
        f["n"] += 1
        if "how many" in q["question"].lower():
            got, _ = count_answer(corpus, q["question"])
            f["hit"] += 1.0 if got is not None and got == str(q.get("answer_notes", "")).strip() else 0.0
        else:
            ids = [d for d, _ in search(corpus, "D", q["question"], k=5, as_of=q.get("as_of"))]
            f["hit"] += recall_at(ids, set(q["sources"]), 5)
    per = {k: {"n": v["n"], "score": round(v["hit"] / max(1, v["n"]), 3)} for k, v in sorted(fam.items())}
    total_n = sum(v["n"] for v in fam.values())
    return {"per_family": per, "overall": round(sum(v["hit"] for v in fam.values()) / max(1, total_n), 3),
            "metric": "exact count for counting questions, recall@5 for the rest"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default="corpus-L1")
    ap.add_argument("--questions", default="evals/questions.yaml")
    ap.add_argument("--name", default="A")
    a = ap.parse_args()
    qs = parse_questions(Path(a.questions))
    sealed = sealed_ids()
    qs = [q for q in qs if q.get("split", "dev") != "sealed" and q["id"] not in sealed and q["sources"]]
    corpus = Corpus(a.corpus)
    out = {"name": a.name, "corpus": a.corpus, "documents": len(corpus.docs),
           "questions": len(qs),
           "chunking": sweep_chunking(corpus, qs),
           "router": router(corpus, qs)}
    Path("results").mkdir(exist_ok=True)
    Path(f"results/study-{a.name}.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "chunking"}, indent=2))
    print("chunking:")
    for r in out["chunking"]:
        print(f"  {r['chunk_words']!s:>9} k={r['k']:2} recall@5={r['recall@5']:.3f} mrr={r['mrr']:.3f} chunks={r['chunks']}")


if __name__ == "__main__":
    main()
