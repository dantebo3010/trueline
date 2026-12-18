"""Run one arm over the frozen question set and report retrieval metrics.

Metrics are computed against the source notes named in each question, so the
score measures retrieval, not whether a model happened to phrase an answer well.

Usage:
    python -m trueline_gate.eval --corpus corpus --questions evals/questions.yaml --arm C
    python -m trueline_gate.eval --corpus corpus --questions evals/questions.yaml --arm D --k 10
"""
from __future__ import annotations

import argparse
import json
import math
import re
from collections import defaultdict
from pathlib import Path

from .retrieval import Corpus, search

LIST_RE = re.compile(r"^\[(.*)\]$")


def parse_questions(path: Path) -> list[dict]:
    """A strict YAML subset: a top-level list of flat mappings.

    Written out instead of importing PyYAML so the harness has no dependencies
    beyond the retrieval stack itself. Anything outside this shape is an error,
    which is deliberate: a question file that silently half-parses is worse than
    one that refuses.
    """
    qs, cur = [], None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split(" #")[0].rstrip()
        if not line.strip() or line.lstrip().startswith("#") or line.strip() == "questions:":
            continue
        m = re.match(r"^\s*-\s+([A-Za-z_]+):\s*(.*)$", line)
        if m:
            cur = {}
            qs.append(cur)
            k, v = m.group(1), m.group(2)
        else:
            m = re.match(r"^\s+([A-Za-z_]+):\s*(.*)$", line)
            if not m or cur is None:
                raise ValueError(f"cannot parse line: {raw!r}")
            k, v = m.group(1), m.group(2)
        v = v.strip()
        lm = LIST_RE.match(v)
        if lm:
            inner = lm.group(1).strip()
            cur[k] = [x.strip().strip("'\"") for x in inner.split(",")] if inner else []
        elif v.lower() in {"true", "false"}:
            cur[k] = v.lower() == "true"
        else:
            cur[k] = v.strip("'\"")
    for q in qs:
        q.setdefault("answerable", True)
        q.setdefault("sources", [])
        if isinstance(q["sources"], str):
            q["sources"] = [q["sources"]]
    return qs


def recall_at(ranked: list[str], gold: set[str], k: int) -> float:
    if not gold:
        return float("nan")
    return len(set(ranked[:k]) & gold) / len(gold)


def mrr(ranked: list[str], gold: set[str]) -> float:
    for i, d in enumerate(ranked, start=1):
        if d in gold:
            return 1.0 / i
    return 0.0


def ndcg_at(ranked: list[str], gold: set[str], k: int) -> float:
    dcg = sum(1.0 / math.log2(i + 1) for i, d in enumerate(ranked[:k], start=1) if d in gold)
    ideal = sum(1.0 / math.log2(i + 1) for i in range(1, min(len(gold), k) + 1))
    return dcg / ideal if ideal else float("nan")


def run(corpus_dir: Path, questions: list[dict], arm: str, k: int) -> dict:
    corpus = Corpus(corpus_dir)
    rows, by_family = [], defaultdict(lambda: {"n": 0, "r5": 0.0, "r10": 0.0, "mrr": 0.0, "ndcg": 0.0})
    for q in questions:
        if not q.get("sources"):
            continue  # unanswerable or unfilled: counted separately, not scored on recall
        ranked = [d for d, _ in search(corpus, arm, q["question"], k=k, as_of=q.get("as_of"))]
        gold = set(q["sources"])
        r = {"id": q["id"], "family": q.get("family", "?"), "question": q["question"],
             "recall@5": recall_at(ranked, gold, 5), "recall@10": recall_at(ranked, gold, 10),
             "mrr": mrr(ranked, gold), "ndcg@10": ndcg_at(ranked, gold, 10),
             "ranked_top3": ranked[:3], "gold": sorted(gold)}
        rows.append(r)
        f = by_family[r["family"]]
        f["n"] += 1
        f["r5"] += 0.0 if math.isnan(r["recall@5"]) else r["recall@5"]
        f["r10"] += 0.0 if math.isnan(r["recall@10"]) else r["recall@10"]
        f["mrr"] += r["mrr"]
        f["ndcg"] += 0.0 if math.isnan(r["ndcg@10"]) else r["ndcg@10"]

    summary = {fam: {"n": v["n"],
                     "recall@5": round(v["r5"] / v["n"], 3),
                     "recall@10": round(v["r10"] / v["n"], 3),
                     "mrr": round(v["mrr"] / v["n"], 3),
                     "ndcg@10": round(v["ndcg"] / v["n"], 3)}
               for fam, v in sorted(by_family.items())}
    overall_n = sum(v["n"] for v in by_family.values()) or 1
    overall = {"n": overall_n,
               "recall@5": round(sum(v["r5"] for v in by_family.values()) / overall_n, 3),
               "recall@10": round(sum(v["r10"] for v in by_family.values()) / overall_n, 3),
               "mrr": round(sum(v["mrr"] for v in by_family.values()) / overall_n, 3),
               "ndcg@10": round(sum(v["ndcg"] for v in by_family.values()) / overall_n, 3)}
    return {"arm": arm, "k": k, "corpus": str(corpus_dir), "overall": overall,
            "by_family": summary, "rows": rows}


def markdown(res: dict) -> str:
    out = [f"| family | n | recall@5 | recall@10 | MRR | nDCG@10 |", "|---|---|---|---|---|---|"]
    for fam, v in res["by_family"].items():
        out.append(f"| {fam} | {v['n']} | {v['recall@5']:.2f} | {v['recall@10']:.2f} | {v['mrr']:.2f} | {v['ndcg@10']:.2f} |")
    o = res["overall"]
    out.append(f"| **all** | {o['n']} | {o['recall@5']:.2f} | {o['recall@10']:.2f} | {o['mrr']:.2f} | {o['ndcg@10']:.2f} |")
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default="corpus")
    ap.add_argument("--questions", default="evals/questions.yaml")
    ap.add_argument("--arm", default="C")
    ap.add_argument("--k", type=int, default=10)
    ap.add_argument("--out", default=None)
    ap.add_argument("--split", default="dev", choices=["dev", "sealed", "all"],
                    help="dev is the default; sealed questions are scored once, at the end")
    ap.add_argument("--unseal", action="store_true",
                    help="allow scoring the sealed split; log the run, because using it twice makes it dev")
    a = ap.parse_args()
    qs = parse_questions(Path(a.questions))
    sealed_ids = set()
    sp = Path("evals/sealed.json")
    if sp.exists():
        sealed_ids = set(json.loads(sp.read_text())["ids"])
    if a.split == "sealed" and not a.unseal:
        raise SystemExit("sealed split is sealed: pass --unseal to score it, once")
    if a.split == "dev":
        qs = [q for q in qs if q.get("id") not in sealed_ids]
    elif a.split == "sealed":
        qs = [q for q in qs if q.get("id") in sealed_ids]
    if a.split == "sealed":
        log = Path("results/sealed-runs.log")
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a") as fh:
            fh.write(f"{a.arm} {a.corpus} {len(qs)} questions\n")
    res = run(Path(a.corpus), qs, a.arm, a.k)
    out = Path(a.out or f"results/arm-{a.arm}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(markdown(res))
    print(f"\n{len(res['rows'])} scored questions, {len(qs) - len(res['rows'])} unanswerable or unfilled")
    print(f"written: {out}")


if __name__ == "__main__":
    main()
