"""Redundancy-aware scoring.

Plain recall treats two near-identical notes as two independent wins. That is how a
duplicate-heavy corpus rewards an arm for returning the same belief twice, and it is
why thread collapse looked like it worked on a small set and then did not.

This scores at the level of distinct content: gold notes are clustered by near
duplicate, and an arm is credited once per cluster it reaches, not once per note.

    python -m verbatim_gate.redundancy --corpus corpus-L1 --questions evals/questions.yaml
"""
from __future__ import annotations

import argparse, json, re
from collections import defaultdict
from pathlib import Path

from .eval import parse_questions
from .retrieval import Corpus, search

WORD = re.compile(r"\w+")


def shingles(text: str, n: int = 6) -> set[str]:
    w = WORD.findall(text.lower())
    return {" ".join(w[i:i + n]) for i in range(max(0, len(w) - n + 1))}


def cluster_ids(corpus: Corpus, ids: list[str], threshold: float = 0.5) -> dict[str, str]:
    """Map each note to a cluster representative, by near-duplicate overlap."""
    sh = {i: shingles(corpus.by_id[i].text) for i in ids if i in corpus.by_id}
    rep: dict[str, str] = {}
    clusters: list[tuple[str, set[str]]] = []
    for i in ids:
        s = sh.get(i)
        if s is None:
            continue
        for r, rs in clusters:
            inter = len(s & rs)
            if inter and inter / len(s | rs) >= threshold:
                rep[i] = r
                break
        else:
            clusters.append((i, s))
            rep[i] = i
    return rep


def score(corpus: Corpus, questions: list[dict], arm: str, k: int = 5) -> dict:
    plain = cluster = 0.0
    n = 0
    per_family = defaultdict(lambda: {"n": 0, "plain": 0.0, "cluster": 0.0})
    for q in questions:
        gold = q["sources"]
        if not gold:
            continue
        rep = cluster_ids(corpus, gold)
        gold_clusters = set(rep.values())
        got = [d for d, _ in search(corpus, arm, q["question"], k=k, as_of=q.get("as_of"))]
        plain_hit = len(set(got) & set(gold)) / len(gold)
        # credit one per distinct gold cluster reached, capped at the number of clusters
        got_clusters = {rep.get(d, d) for d in got}
        cluster_hit = len(got_clusters & gold_clusters) / max(1, len(gold_clusters))
        plain += plain_hit
        cluster += cluster_hit
        n += 1
        f = per_family[q["family"]]
        f["n"] += 1
        f["plain"] += plain_hit
        f["cluster"] += cluster_hit
    return {"arm": arm, "n": n,
            "recall@5_plain": round(plain / max(1, n), 3),
            "recall@5_redundancy_aware": round(cluster / max(1, n), 3),
            "inflation": round((plain - cluster) / max(1, n), 3),
            "by_family": {k: {"n": v["n"], "plain": round(v["plain"] / v["n"], 3),
                              "cluster": round(v["cluster"] / v["n"], 3)}
                          for k, v in sorted(per_family.items())}}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default="corpus-L1")
    ap.add_argument("--questions", default="evals/questions.yaml")
    ap.add_argument("--arms", default="BCD", help="any of B C D E E+; E and E+ are slow")
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    qs = parse_questions(Path(a.questions))
    qs = [q for q in qs if q.get("split", "dev") != "sealed"]
    corpus = Corpus(a.corpus)
    rows = []
    arms = []
    for tok in a.arms.replace(",", " ").split():
        if tok in {"A", "B", "C", "D", "E", "E+", "F", "G"}:
            arms.append(tok)
        else:
            arms.extend(list(tok))
    for arm in arms:
        try:
            rows.append(score(corpus, qs, arm, a.k))
        except ImportError:
            rows.append({"arm": arm, "status": "skipped"})
        except NotImplementedError:
            continue
    out = {"corpus": a.corpus, "documents": len(corpus.docs), "k": a.k, "arms": rows}
    p = Path(a.out or "results/redundancy.json")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=2), encoding="utf-8")
    for r in rows:
        if "status" in r:
            print(f"{r['arm']}: {r['status']}")
        else:
            print(f"{r['arm']}: plain {r['recall@5_plain']:.3f}  redundancy-aware {r['recall@5_redundancy_aware']:.3f}  inflation {r['inflation']:+.3f}")
    print(f"written: {p}")


if __name__ == "__main__":
    main()
