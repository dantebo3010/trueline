"""The corpus-size sweep: does retrieval hold up as the corpus grows?

Runs the same questions against the same vault at three corpus levels and reports,
per arm, quality and the share of the corpus the answer step has to read. The cost
side is exact. The quality side is exact too, for retrieval. The arm A crossover
(answer quality of full context) needs a language model and is reported as pending
rather than guessed.

    python -m trueline_gate.sweep --questions tests/vault-s-questions.yaml
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .eval import parse_questions, run

LEVELS = [("L1", "notes only"), ("L2", "notes + conversations"), ("L3", "notes + conversations + work")]
ARMS = [("B", "dense"), ("C", "bm25"), ("D", "hybrid")]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--questions", default="tests/vault-s-questions.yaml")
    ap.add_argument("--k", type=int, default=5)
    a = ap.parse_args()
    qs = parse_questions(Path(a.questions))
    sp = Path("evals/sealed.json")
    if sp.exists():
        sealed = set(json.loads(sp.read_text())["ids"])
        qs = [q for q in qs if q["id"] not in sealed]  # the sealed split is never used to compare arms
    out = {"levels": [], "arms": [x[0] for x in ARMS], "k": a.k}
    for level, label in LEVELS:
        corpus = Path(f"corpus-{level}")
        if not (corpus / "documents.jsonl").exists():
            print(f"skip {level}: no corpus at {corpus}")
            continue
        census = json.loads((corpus / "documents.jsonl").read_text().count("") and "{}" or "{}")
        docs = [json.loads(l) for l in (corpus / "documents.jsonl").open(encoding="utf-8") if l.strip()]
        tokens = sum(len(d["text"]) // 4 for d in docs)
        row = {"level": level, "label": label, "documents": len(docs), "tokens": tokens, "arms": {}}
        for arm, name in ARMS:
            try:
                res = run(corpus, qs, arm, a.k)
            except ImportError as exc:
                row["arms"][arm] = {"name": name, "status": f"skipped: {exc}"}
                continue
            o = res["overall"]
            ctx = a.k * (tokens / max(1, len(docs)))
            row["arms"][arm] = {"name": name, "n": o["n"], "recall@5": o["recall@5"],
                                "mrr": o["mrr"], "ndcg@10": o["ndcg@10"],
                                "context_tokens": round(ctx), "share_of_corpus": round(ctx / max(1, tokens), 4)}
        out["levels"].append(row)
        print(f"{level}: {len(docs)} docs, {tokens} tokens, " +
              " | ".join(f"{v.get('name')} {v.get('recall@5', '-')}" for v in row["arms"].values()))
    Path("results").mkdir(exist_ok=True)
    Path("results/sweep.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("written: results/sweep.json")


if __name__ == "__main__":
    main()
