"""Deterministic scoring of answers. No judge, no model, no opinion.

Every check here is mechanical, which is the point: it cannot drift, it cannot be
talked into a verdict, and a stranger can reproduce it.

    python -m verbatim_gate.score --corpus corpus-L1 --arm D
"""
from __future__ import annotations

import argparse, json, re
from collections import defaultdict
from pathlib import Path

from .answers import answer_one
from .eval import parse_questions
from .retrieval import Corpus


def cited_ok(ans: dict, gold: set[str]) -> bool:
    return bool(set(ans["cited"]) & gold)


def quote_exact(ans: dict, gold_answer: str) -> bool:
    body = re.sub(r"\s*\[d[0-9a-f]+\]\s*$", "", ans["text"]).strip()
    return body == gold_answer.strip()


def score(corpus: Corpus, arm: str, questions: list[dict], k: int = 5) -> dict:
    rows, fam = [], defaultdict(lambda: {"n": 0, "answered": 0, "correct_cite": 0,
                                         "exact": 0, "refused": 0, "gold": 0})
    for q in questions:
        ans = answer_one(corpus, arm, q, k)
        gold = set(q["sources"])
        answerable = q["answerable"]
        exact = quote_exact(ans, q.get("answer_notes", "")) if answerable else None
        row = {"id": q["id"], "family": q["family"], "answerable": answerable,
               "refused": ans["refused"], "cited_ok": cited_ok(ans, gold) if answerable and not ans["refused"] else None,
               "exact": exact, "text": ans["text"][:160]}
        rows.append(row)
        f = fam[q["family"]]
        f["n"] += 1
        f["gold"] += 1 if answerable else 0
        f["answered"] += 0 if ans["refused"] else 1
        f["refused"] += 1 if ans["refused"] else 0
        f["correct_cite"] += 1 if row["cited_ok"] else 0
        f["exact"] += 1 if exact else 0

    answerable = [r for r in rows if r["answerable"]]
    unans = [r for r in rows if not r["answerable"]]
    answered = [r for r in answerable if not r["refused"]]
    refusals = [r for r in rows if r["refused"]]
    correct_refusals = [r for r in refusals if not r["answerable"]]
    return {
        "arm": arm, "n": len(rows),
        "coverage": round(len(answered) / max(1, len(answerable)), 3),
        "citation_precision": round(sum(1 for r in answered if r["cited_ok"]) / max(1, len(answered)), 3),
        "quote_exact_rate": round(sum(1 for r in answered if r["exact"]) / max(1, len(answered)), 3),
        "abstention_precision": round(len(correct_refusals) / max(1, len(refusals)), 3),
        "abstention_recall": round(len(correct_refusals) / max(1, len(unans)), 3),
        "by_family": {k: {kk: (round(vv / max(1, v["n"]), 3) if kk in {"answered", "refused"} else vv)
                          for kk, vv in v.items()} for k, v in sorted(fam.items())},
        "rows": rows,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default="corpus-L1")
    ap.add_argument("--arm", default="D")
    ap.add_argument("--questions", default="evals/questions.yaml")
    ap.add_argument("--split", default="dev", choices=["dev", "sealed"])
    ap.add_argument("--unseal", action="store_true")
    a = ap.parse_args()
    qs = parse_questions(Path(a.questions))
    sp = Path("evals/sealed.json")
    sealed = set(json.loads(sp.read_text())["ids"]) if sp.exists() else set()
    if a.split == "sealed" and not a.unseal:
        raise SystemExit("sealed split is sealed: pass --unseal to score it, once")
    qs = [q for q in qs if (q["id"] in sealed) == (a.split == "sealed")]
    if a.split == "sealed":
        Path("results/sealed-runs.log").parent.mkdir(parents=True, exist_ok=True)
        with Path("results/sealed-runs.log").open("a") as fh:
            fh.write(f"score {a.arm} {a.corpus} {len(qs)} questions\n")
    res = score(Corpus(a.corpus), a.arm, qs)
    out = Path(f"results/scored-{a.arm}-{a.split}.json")
    out.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "rows"}, indent=2))
    print(f"written: {out}")


if __name__ == "__main__":
    main()
