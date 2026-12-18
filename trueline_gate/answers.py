"""The answer tier, without a language model.

An extractive answerer: take the retrieved notes, pick the sentence that best
matches the question, return it with a citation, and refuse when nothing clears a
threshold. That is a weak answerer and a fair one: it isolates retrieval from
generation, it is deterministic, and it costs nothing, so the whole table can be
rebuilt by anyone.

    python -m trueline_gate.answers --corpus corpus-L1 --arm D --split dev
"""
from __future__ import annotations

import argparse, json, re
from pathlib import Path

from .eval import parse_questions
from .retrieval import Corpus, search

STOP = set("the a an and or but if then than that this these those i me my we our you your he she it its of to in on for with at by from as is are was were be been being do does did have has had not no so very just about what when where which who how why did write think".split())


def content_terms(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]{4,}", text.lower()) if w not in STOP}


def best_sentence(question: str, text: str) -> tuple[str, float]:
    q = content_terms(question)
    best, best_score = "", 0.0
    for sent in re.split(r"(?<=[.!?])\s+", text):
        if len(sent) < 20:
            continue
        s = content_terms(sent)
        if not s:
            continue
        score = len(q & s) / (len(q) or 1)
        if score > best_score:
            best, best_score = sent.strip(), score
    return best, best_score


def answer_one(corpus: Corpus, arm: str, q: dict, k: int = 5, floor: float = 0.34) -> dict:
    ranked = search(corpus, arm, q["question"], k=k, as_of=q.get("as_of"))
    if not ranked:
        return {"id": q["id"], "text": "NOT IN NOTES", "cited": [], "refused": True, "score": 0.0}
    sent, score = best_sentence(q["question"], corpus.by_id[ranked[0][0]].text)
    if score < floor or not sent:
        return {"id": q["id"], "text": "NOT IN NOTES", "cited": [], "refused": True, "score": score}
    doc_id = ranked[0][0]
    return {"id": q["id"], "text": f"{sent} [{doc_id}]", "cited": [doc_id], "refused": False,
            "score": round(score, 3)}

if __name__ == "__main__":
    raise SystemExit("this module has no command line of its own: use `trueline answers`")
