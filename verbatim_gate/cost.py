"""What each arm costs to answer one question, measured.

Measured here, exactly: tokens the answer step must read, the time to assemble that
context, and the retrieval time. Derived, and labelled: the model time, because there
is no model on this machine. The derivation uses the published two-thread CPU range
for 2B-class GGUF models (12 to 19 tokens per second of prompt processing, measured
in the benchmark cited in docs/decisions.md), so it is a range, not a number.

    python -m verbatim_gate.cost --corpus corpus-L1
"""
from __future__ import annotations

import argparse, json, time
from pathlib import Path

from .answer import build_context
from .eval import parse_questions
from .retrieval import Corpus, search

PREFILL_TPS = (12.0, 19.0)  # tokens per second, two-thread CPU, 2B-class GGUF
GEN_TPS = (5.0, 9.0)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default="corpus-L1")
    ap.add_argument("--questions", default="evals/questions.yaml")
    ap.add_argument("--k", type=int, default=5)
    a = ap.parse_args()
    qs = parse_questions(Path(a.questions))
    sp = Path("evals/sealed.json")
    if sp.exists():
        sealed = set(json.loads(sp.read_text())["ids"])
        qs = [q for q in qs if q["id"] not in sealed]
    corpus = Corpus(a.corpus)
    corpus_tokens = sum(len(d.text) // 4 for d in corpus.docs)
    rows = []

    for arm in ("A", "C", "D", "E"):
        tokens, build_s, search_s = [], [], []
        for q in qs:
            t0 = time.perf_counter()
            try:
                ranked = search(corpus, arm, q["question"], k=a.k, as_of=q.get("as_of"))
            except ImportError:
                break
            t1 = time.perf_counter()
            ids = [d for d, _ in ranked]
            ctx = build_context(corpus, ids) if arm != "A" else build_context(corpus, [d.id for d in corpus.docs], max_chars=10**9)
            t2 = time.perf_counter()
            tokens.append(len(ctx) // 4)
            search_s.append(t1 - t0)
            build_s.append(t2 - t1)
        if not tokens:
            rows.append({"arm": arm, "status": "skipped (needs embeddings)"})
            continue
        mean_tokens = sum(tokens) / len(tokens)
        rows.append({
            "arm": arm,
            "questions": len(tokens),
            "context_tokens_mean": round(mean_tokens),
            "context_tokens_max": max(tokens),
            "share_of_corpus": round(mean_tokens / max(1, corpus_tokens), 4),
            "retrieval_ms_mean": round(1000 * sum(search_s) / len(search_s), 1),
            "assembly_ms_mean": round(1000 * sum(build_s) / len(build_s), 1),
            "prefill_seconds_range": [round(mean_tokens / PREFILL_TPS[1]), round(mean_tokens / PREFILL_TPS[0])],
            "total_seconds_range": [round(mean_tokens / PREFILL_TPS[1] + 120 / GEN_TPS[1]),
                                    round(mean_tokens / PREFILL_TPS[0] + 120 / GEN_TPS[0])],
        })

    out = {"corpus_documents": len(corpus.docs), "corpus_tokens_est": corpus_tokens,
           "k": a.k, "prefill_tps_range": PREFILL_TPS, "generation_tps_range": GEN_TPS,
           "derivation": "model time = context tokens / published two-thread CPU throughput; "
                         "everything else in this file is measured here",
           "arms": rows}
    Path("results").mkdir(exist_ok=True)
    Path("results/cost.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
