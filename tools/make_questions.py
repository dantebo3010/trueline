"""Build the 80-question set mechanically, from a corpus, with extracted answers.

Two rules are enforced here rather than promised in prose:

1. Every answer is literally in the note the question names. Each answer string is
   checked as a substring of that note's text at build time; a question whose answer
   is not found is dropped, not softened.
2. Twenty questions are sealed. They are chosen by hash, recorded with a digest, and
   `verbatim_gate/eval.py` refuses to score them unless --unseal is passed. Sealing is a file
   plus a check, not a note to self.

    python -m tools.make_questions --corpus corpus-L1 --out evals/questions.yaml
"""
from __future__ import annotations

import argparse, hashlib, json, random, re
from pathlib import Path

FAMILY_COUNTS = {"pinpoint": 16, "current_belief": 14, "superseded": 12,
                 "aggregation": 12, "multi_hop": 12, "unanswerable": 14}
SEALED_N = 20
STOP = set("the a an and or but if then than that this these those i me my we our you your he she it its of to in on for with at by from as is are was were be been being do does did have has had not no so very just about what when where which who how why".split())


def load(corpus: Path) -> list[dict]:
    return [json.loads(l) for l in (corpus / "documents.jsonl").open(encoding="utf-8") if l.strip()]


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if len(s.strip()) > 25]


def key_tokens(s: str) -> list[str]:
    return [w for w in re.findall(r"[A-Za-z]{5,}", s.lower()) if w not in STOP]


def build(docs: list[dict], seed: int = 5) -> list[dict]:
    rng = random.Random(seed)
    by_id = {d["id"]: d for d in docs}
    notes = [d for d in docs if d["source"] in {"keep", "journal", "note", "daily", "quote"}]
    qs: list[dict] = []

    def add(family, question, sources, answer, stale=None, answerable=True):
        for sid in sources:
            d = by_id.get(sid)
            if d is None:
                return
        if answerable and answer and not any(answer in by_id[s]["text"] for s in sources):
            return  # rule 1: the answer has to be in the note, or the question does not ship
        qs.append({"id": f"v{len(qs)+1:03d}", "family": family, "question": question,
                   "sources": sources, "stale": stale or [], "answerable": answerable,
                   "answer": answer, "as_of": "2026-12-17"})

    # pinpoint: a sentence with a rare word, asked by that word
    used = set()
    cands = []
    for d in notes:
        for s in sentences(d["text"]):
            toks = key_tokens(s)
            if len(toks) >= 2:
                cands.append((d["id"], s, toks))
    rng.shuffle(cands)
    for doc_id, sent, toks in cands:
        if len([q for q in qs if q["family"] == "pinpoint"]) >= FAMILY_COUNTS["pinpoint"]:
            break
        tok = toks[0]
        if tok in used:
            continue
        used.add(tok)
        add("pinpoint", f"what did I write about {tok}", [doc_id], sent)

    # belief threads: same topic, several dates
    threads: dict[str, list[dict]] = {}
    for d in notes:
        m = re.match(r"^(?:\d{4}-\d{2}-\d{2} )?-? ?(.+?) note \d+$", d["title"]) or \
            re.match(r"^(?:\d{4}-\d{2}-\d{2} )?- (.+)$", d["title"])
        if m:
            topic = m.group(1).strip().lower()
            threads.setdefault(topic, []).append(d)
    threads = {k: sorted(v, key=lambda x: x["date"]) for k, v in threads.items() if len(v) >= 2}

    for topic, ds in list(threads.items()):
        if len([q for q in qs if q["family"] == "current_belief"]) >= FAMILY_COUNTS["current_belief"]:
            break
        newest = ds[-1]
        sent = sentences(newest["text"])
        if not sent:
            continue
        add("current_belief", f"what do I think about {topic} now", [newest["id"]], sent[0])

    for topic, ds in list(threads.items()):
        if len([q for q in qs if q["family"] == "superseded"]) >= FAMILY_COUNTS["superseded"]:
            break
        newest, oldest = ds[-1], ds[0]
        sent = sentences(newest["text"])
        if not sent or newest["id"] == oldest["id"]:
            continue
        add("superseded", f"did my view on {topic} change, and where did it land",
            [newest["id"]], sent[0], stale=[oldest["id"]])

    # aggregation: counts computed from the corpus, answer is the number
    def count_questions():
        targets = [("skip", r"\b[Ss]kipped the run\b"), ("run", r"\bRan in the morning\b"),
                   ("quote", r"Quote worth keeping"), ("meeting", r"\bMet [A-Z][a-z]+ about\b")]
        for label, pattern in targets:
            rx = re.compile(pattern)
            hits = [d["id"] for d in notes if rx.search(d["text"])]
            if 3 <= len(hits) <= 40:
                yield label, hits

    for label, hits in count_questions():
        if len([q for q in qs if q["family"] == "aggregation"]) >= FAMILY_COUNTS["aggregation"]:
            break
        add("aggregation", f"how many notes mention {label}", hits, str(len(hits)))
    # fill the rest of the family with counts over months
    months: dict[str, list[str]] = {}
    for d in notes:
        months.setdefault(d["date"][:7], []).append(d["id"])
    for month, ids in sorted(months.items()):
        if len([q for q in qs if q["family"] == "aggregation"]) >= FAMILY_COUNTS["aggregation"]:
            break
        if 3 <= len(ids) <= 30:
            add("aggregation", f"how many notes did I write in {month}", ids, str(len(ids)))

    # multi-hop: two notes sharing a proper noun
    names = ["Ravi", "Meera", "Anand", "Sana", "Joseph", "Pune", "Hyderabad", "Chennai", "Kochi"]
    for name in names:
        pair = [d for d in notes if name in d["text"]][:2]
        if len(pair) == 2 and pair[0]["id"] != pair[1]["id"]:
            s1, s2 = sentences(pair[0]["text"]), sentences(pair[1]["text"])
            if s1 and s2:
                add("multi_hop", f"what did I write about {name}", [pair[0]["id"], pair[1]["id"]], s1[0])
        if len([q for q in qs if q["family"] == "multi_hop"]) >= FAMILY_COUNTS["multi_hop"]:
            break

    # multi-hop fallback: a rare token shared by exactly two notes
    from collections import defaultdict as _dd
    index = _dd(list)
    for d in notes:
        for tok in {t for t in key_tokens(d["text"])}:
            index[tok].append(d["id"])
    for tok, ids in sorted(index.items(), key=lambda kv: len(kv[1])):
        if len([q for q in qs if q["family"] == "multi_hop"]) >= FAMILY_COUNTS["multi_hop"]:
            break
        if len(ids) == 2 and ids[0] != ids[1]:
            s1 = sentences(by_id[ids[0]]["text"])
            if s1:
                add("multi_hop", f"what did I write about {tok}", ids, s1[0])

    # unanswerable: a term that appears nowhere in the corpus
    absent = ["passport", "dentist", "landlord", "salary slip", "vaccination", "aadhaar",
              "insurance policy", "blood group", "vehicle registration", "electricity bill",
              "credit score", "pan card", "rent agreement", "medical prescription"]
    for term in absent:
        if len([q for q in qs if q["family"] == "unanswerable"]) >= FAMILY_COUNTS["unanswerable"]:
            break
        if not any(term in d["text"].lower() for d in docs):
            add("unanswerable", f"what is in my {term}", [], "", answerable=False)

    return qs


def seal(qs: list[dict]) -> tuple[list[dict], list[dict]]:
    """Twenty questions by hash. Deterministic, so the split cannot drift."""
    order = sorted(qs, key=lambda q: hashlib.sha256(("seal:" + q["id"] + q["question"]).encode()).hexdigest())
    sealed_ids = {q["id"] for q in order[:SEALED_N]}
    for q in qs:
        q["split"] = "sealed" if q["id"] in sealed_ids else "dev"
    return qs, [q for q in qs if q["split"] == "sealed"]


def write_yaml(qs: list[dict], path: Path) -> None:
    lines = ["# Generated by tools/make_questions.py. Do not hand-edit; regenerate.",
             "# split: dev questions are for tuning, sealed questions are for the final number only.",
             "questions:"]
    for q in qs:
        lines += [f"  - id: {q['id']}", f"    family: {q['family']}",
                  f"    question: {q['question']}",
                  f"    sources: [{', '.join(q['sources'])}]",
                  f"    answerable: {'true' if q['answerable'] else 'false'}",
                  f"    answer_notes: {q['answer']}", f"    as_of: {q['as_of']}",
                  f"    split: {q['split']}"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", default="corpus-L1")
    ap.add_argument("--out", default="evals/questions.yaml")
    ap.add_argument("--sealed-out", default="evals/sealed.json")
    a = ap.parse_args()
    docs = load(Path(a.corpus))
    qs = build(docs)
    qs, sealed = seal(qs)
    write_yaml(qs, Path(a.out))
    digest = hashlib.sha256(json.dumps([{k: q[k] for k in ("id", "question", "answer")} for q in sealed],
                                       sort_keys=True).encode()).hexdigest()
    Path(a.sealed_out).write_text(json.dumps(
        {"count": len(sealed), "digest": digest,
         "ids": [q["id"] for q in sealed],
         "rule": "scored once, at the end; never used to choose between arms"}, indent=2), encoding="utf-8")
    from collections import Counter
    print(f"{len(qs)} questions: {dict(Counter(q['family'] for q in qs))}")
    print(f"sealed: {len(sealed)} (digest {digest[:12]})")
    print(f"written: {a.out}, {a.sealed_out}")


if __name__ == "__main__":
    main()
