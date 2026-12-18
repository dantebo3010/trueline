"""Corpora that differ in exactly one property, so the fusion question can be asked.

Baseline plus five single-property variants: note length, identifier density,
vocabulary overlap between questions and notes, near-duplicate density, and
question phrasing. One factor at a time, everything else held fixed.

    python -m tools.make_shape --out tests/shapes
"""
from __future__ import annotations

import argparse, hashlib, json, random
from pathlib import Path

TOPICS = ["budget", "training", "laptop", "move", "sleep", "reading", "travel",
          "savings", "family", "phone", "writing", "job"]
FILLER = ("kept the list short", "read for an hour", "walked to the market",
          "cleared the desk", "paid the bills early", "cooked instead of ordering",
          "took the long way back", "deleted an app", "booked the ticket",
          "said no to one thing", "started with the hard thing", "two hours of quiet")


def did(path: str) -> str:
    return "d" + hashlib.sha1(path.encode()).hexdigest()[:10]


def build(out: Path, seed: int, note_words: int, id_frac: float, overlap: float,
          dup_frac: float, q_style: str) -> dict:
    rng = random.Random(seed)
    docs = []
    for i in range(240):
        topic = TOPICS[i % len(TOPICS)]
        words = [topic] * max(1, int(note_words * (0.35 + 0.4 * overlap)))
        while len(words) < note_words:
            words.append(rng.choice(FILLER).split()[0] if rng.random() < 0.5 else topic)
        body = " ".join(words[:note_words])
        if rng.random() < id_frac:
            body += f" Order {rng.randint(10000, 99999)} ticket {rng.randint(1000, 9999)}."
        path = f"Keep/{topic} {i:03d}.md"
        docs.append({"path": path, "text": body})
    copies = int(len(docs) * dup_frac)
    for i in range(copies):
        src = docs[rng.randrange(len(docs))]
        docs.append({"path": src["path"].replace(".md", f" copy {i}.md"), "text": src["text"]})

    if out.exists():
        import shutil; shutil.rmtree(out)
    for d in docs:
        p = out / d["path"]
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(d["text"] + "\n", encoding="utf-8")

    qs, n = [], 0
    for d in docs[:40]:
        topic = Path(d["path"]).stem.split()[0]
        if q_style == "keyword":
            q = f"{topic} order" if "Order" in d["text"] else topic
        else:
            q = f"what did I write about {topic}"
        n += 1
        qs.append({"id": f"s{n:03d}", "family": "pinpoint", "question": q,
                   "sources": [did(d["path"])], "answerable": True,
                   "answer_notes": d["text"][:40], "as_of": "2026-12-17", "split": "dev"})
    lines = ["questions:"]
    for q in qs:
        lines += [f"  - id: {q['id']}", f"    family: {q['family']}", f"    question: {q['question']}",
                  f"    sources: [{', '.join(q['sources'])}]", "    answerable: true",
                  f"    answer_notes: {q['answer_notes']}", f"    as_of: {q['as_of']}", "    split: dev"]
    (out.parent / f"{out.name}-questions.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"name": out.name, "documents": len(docs), "note_words": note_words,
            "id_frac": id_frac, "overlap": overlap, "dup_frac": dup_frac, "q_style": q_style}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="tests/shapes")
    a = ap.parse_args()
    root = Path(a.out)
    root.mkdir(parents=True, exist_ok=True)
    base = dict(seed=41, note_words=60, id_frac=0.0, overlap=0.5, dup_frac=0.0, q_style="natural")
    variants = {
        "base": {},
        "short-notes": {"note_words": 15},
        "long-notes": {"note_words": 160},
        "identifier-heavy": {"id_frac": 0.8},
        "low-overlap": {"overlap": 0.05},
        "duplicate-heavy": {"dup_frac": 0.4},
        "keyword-questions": {"q_style": "keyword"},
    }
    manifest = []
    for name, override in variants.items():
        params = {**base, **override}
        info = build(root / name, **params)
        manifest.append(info)
        print(f"{name:20} docs={info['documents']:4} words={info['note_words']:4} "
              f"ids={info['id_frac']:.1f} overlap={info['overlap']:.2f} dups={info['dup_frac']:.1f} q={info['q_style']}")
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
