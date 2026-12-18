"""What a stranger should actually do with their corpus.

Runs the arms that need no model, then says which stack to use and why, in one
sentence, with the number that decided it.

    python -m verbatim_gate.recommend --corpus corpus-mynotes --questions evals/questions-mynotes.yaml
"""
from __future__ import annotations

import argparse, json
from pathlib import Path

from .eval import parse_questions, run

FUSION_GAP = 0.15  # measured on the shape study: above this, fusion costs more than it adds


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", required=True)
    ap.add_argument("--questions", required=True)
    ap.add_argument("--k", type=int, default=5)
    a = ap.parse_args()
    qs = [q for q in parse_questions(Path(a.questions)) if q.get("split", "dev") != "sealed"]
    scores, errs = {}, {}
    for arm, name in (("B", "dense"), ("C", "bm25"), ("D", "hybrid")):
        try:
            scores[name] = run(Path(a.corpus), qs, arm, a.k)["overall"]["recall@5"]
        except ImportError as exc:
            errs[name] = str(exc).split("\n")[0]
    if not scores:
        print("no arms could run; install the retrieval stack with `make setup`")
        return
    ranked = sorted(scores.items(), key=lambda kv: -kv[1])
    best, best_score = ranked[0]
    gap = abs(scores.get("dense", 0) - scores.get("bm25", 0))
    lines = [f"corpus: {a.corpus}   questions: {len(qs)}   k: {a.k}",
             "  " + "  ".join(f"{n} {v:.2f}" for n, v in scores.items())]
    if gap >= FUSION_GAP:
        verdict = (f"use {best} and skip fusion: the two single retrievers differ by {gap:.2f} recall, "
                   f"and fusion pulls the stronger one toward the weaker. Measured across corpus shapes, "
                   f"fusion cost up to 0.20 recall exactly in this case.")
    else:
        verdict = (f"hybrid is safe here: dense and BM25 are within {gap:.2f} of each other, which is "
                   f"the regime where fusion measured a gain rather than a loss.")
    lines.append("  verdict: " + verdict)
    lines.append("  always: strip chat scaffolding before indexing, route counting questions to a tool, "
                 "and do not add a reranker without solving recency first.")
    out = {"corpus": a.corpus, "questions": len(qs), "scores": scores, "gap": round(gap, 3),
           "best_single": best, "verdict": verdict, "errors": errs}
    Path("results").mkdir(exist_ok=True)
    Path(f"results/recommend-{Path(a.corpus).name}.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
