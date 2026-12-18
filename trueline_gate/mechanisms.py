"""Why each failure happens, tested rather than asserted.

Three findings came out of the first runs. Each gets a mechanism test and one
ablation that could falsify it.

M1  the reranker lost 0.27 recall: is it date-blindness?
    Test: for every question, is the note it ranks first older or newer than the
    gold note? Ablation: put the date in the text the cross-encoder reads. If the
    older-bias is not date-blindness, that changes nothing.

M2  BM25 halved when conversations entered the corpus: is it boilerplate tokens?
    Test: what share of the winning document's score comes from terms that appear
    in more than 20% of documents? Ablation: drop the chat scaffolding and index
    without stopwords. If boilerplate is the cause, recall recovers.

M3  aggregation is near zero on every arm: is the answer outside the top-k?
    Test: recall at k = 5, 10, 20, 50, 100, 200, and whether every gold note is
    reachable at all. If it is a ceiling, k=50 fixes it. If not, retrieval is not
    the problem and the family needs a counting tool.

    python -m trueline_gate.mechanisms
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path

from .bm25 import BM25, tokenize
from .eval import parse_questions
from .retrieval import Corpus, search

STOP = set("the a an and or but if then than that this these those i me my we our you your he she it its of to in on for with at by from as is are was were be been being do does did have has had not no so very just about what when where which who how why".split())


def qs_dev():
    sp = Path("evals/sealed.json")
    sealed = set(json.loads(sp.read_text())["ids"]) if sp.exists() else set()
    return [q for q in parse_questions(Path("evals/questions.yaml"))
            if q.get("id") not in sealed and q.get("sources")]


def m1_reranker(corpus: Corpus, questions: list[dict]) -> dict:
    older = newer = same = unreachable = 0
    deltas = []
    for q in questions:
        gold = q["sources"][0]
        top = search(corpus, "E", q["question"], k=1, as_of=q.get("as_of"))
        if not top:
            unreachable += 1
            continue
        top_id = top[0][0]
        if top_id == gold:
            same += 1
            continue
        gd, td = corpus.by_id[gold].date or "", corpus.by_id[top_id].date or ""
        if td < gd:
            older += 1
            deltas.append(_days(td, gd))
        else:
            newer += 1
            deltas.append(_days(td, gd))
    n = max(1, older + newer + same)
    # ablation: show the date to the reranker
    hits_before = _recall(corpus, questions, "E")
    hits_after = _recall_with_dates(corpus, questions)
    return {"top1_older_than_gold": older, "top1_newer_than_gold": newer,
            "top1_is_gold": same, "no_candidate": unreachable,
            "older_share_of_misses": round(older / max(1, older + newer), 3),
            "median_days_off": int(sorted(deltas)[len(deltas) // 2]) if deltas else 0,
            "recall@5_before": hits_before, "recall@5_with_date_in_text": hits_after}


def _days(a: str, b: str) -> int:
    from datetime import date
    try:
        return abs((date.fromisoformat(b) - date.fromisoformat(a)).days)
    except ValueError:
        return 0


def _recall(corpus: Corpus, questions: list[dict], arm: str) -> float:
    hit = 0
    for q in questions:
        got = {d for d, _ in search(corpus, arm, q["question"], k=5, as_of=q.get("as_of"))}
        hit += len(got & set(q["sources"])) / len(q["sources"])
    return round(hit / max(1, len(questions)), 3)


def _recall_with_dates(corpus: Corpus, questions: list[dict]) -> float:
    hit = 0
    for q in questions:
        base = [d for d, _ in search(corpus, "D", q["question"], k=50)]
        if not base:
            continue
        pairs = [(q["question"], f"[{corpus.by_id[i].date or 'undated'}] {corpus.by_id[i].text}")
                 for i in base]
        ce = corpus.reranker.predict(pairs)
        ranked = [base[j] for j in sorted(range(len(ce)), key=lambda j: -float(ce[j]))][:5]
        hit += len(set(ranked) & set(q["sources"])) / len(q["sources"])
    return round(hit / max(1, len(questions)), 3)


def m2_boilerplate(corpus: Corpus, questions: list[dict]) -> dict:
    n_docs = len(corpus.docs)
    df = Counter()
    for d in corpus.docs:
        df.update(set(tokenize(d.text)))
    boiler = {t for t, c in df.items() if c / n_docs > 0.20}

    def attribution(corp: Corpus) -> dict:
        shares, conv_in_top5 = [], 0
        for q in questions:
            terms = [t for t in tokenize(q["question"]) if t not in STOP]
            scores = corp.bm25.scores(q["question"])
            top_id = max(scores, key=scores.get) if scores else None
            if not top_id:
                continue
            doc_terms = corp.by_id[top_id].text.lower().split()
            b = sum(1 for t in terms if t in boiler and t in doc_terms)
            shares.append(b / max(1, len(terms)))
            top5 = [d for d, _ in search(corp, "C", q["question"], k=5)]
            conv_in_top5 += sum(1 for d in top5 if corp.by_id[d].source == "conversation")
        return {"mean_boilerplate_share_of_query_terms": round(sum(shares) / max(1, len(shares)), 3),
                "conversation_docs_in_top5": conv_in_top5}

    l1 = Corpus("corpus-L1")
    l2 = Corpus("corpus-L2")
    before = attribution(l2)
    recall_before = _recall(l2, questions, "C")

    # ablation: strip the chat scaffolding and stopwords, re-index, re-measure
    stripped = {}
    for d in l2.docs:
        text = re.sub(r"^(me|assistant):", "", d.text, flags=re.M)
        toks = [t for t in tokenize(text) if t not in STOP]
        stripped[d.id] = " ".join(toks)
    bm = BM25(stripped)
    hit = 0
    for q in questions:
        qt = " ".join(t for t in tokenize(q["question"]) if t not in STOP)
        got = {i for i, _ in bm.search(qt, 5)}
        hit += len(got & set(q["sources"])) / len(q["sources"])
    recall_after = round(hit / max(1, len(questions)), 3)
    return {"L1_documents": len(l1.docs), "L2_documents": len(l2.docs),
            "boilerplate_terms": len(boiler),
            "L2_before": {**before, "recall@5": recall_before},
            "L2_after_strip_scaffolding_and_stopwords": {"recall@5": recall_after}}


def m3_aggregation(questions: list[dict]) -> dict:
    corpus = Corpus("corpus-L1")
    agg = [q for q in questions if q["family"] == "aggregation"]
    rows = []
    for k in (5, 10, 20, 50, 100, 200):
        hit = 0
        for q in agg:
            got = {d for d, _ in search(corpus, "C", q["question"], k=k)}
            hit += len(got & set(q["sources"])) / len(q["sources"])
        rows.append({"k": k, "recall": round(hit / max(1, len(agg)), 3)})
    # how many gold notes are reachable at all, at full depth
    full = []
    for q in agg:
        got = {d for d, _ in search(corpus, "C", q["question"], k=len(corpus.docs))}
        full.append(len(got & set(q["sources"])) / len(q["sources"]))
    return {"questions": len(agg), "recall_by_k": rows,
            "gold_reachable_at_full_depth": round(sum(full) / max(1, len(full)), 3),
            "corpus_documents": len(corpus.docs)}


def main() -> None:
    questions = qs_dev()
    corpus = Corpus("corpus-L1")
    # The reranker is the expensive part: 50 candidates per question, twice.
    # Sixteen questions is enough to see a direction and it finishes.
    m1_subset = questions[:16]
    out = {"m1_reranker": m1_reranker(corpus, m1_subset),
           "m2_boilerplate": m2_boilerplate(corpus, questions),
           "m3_aggregation": m3_aggregation(questions),
           "questions_scored": len(questions),
           "m1_questions": len(m1_subset)}
    Path("results").mkdir(exist_ok=True)
    Path("results/mechanisms.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
