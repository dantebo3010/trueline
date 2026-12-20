"""Does a retriever separate on a corpus where the answer is one note?

`docs/ceiling.md` shows that on every corpus this repository already ships, every question a
ranking can decide passes, so recall there cannot tell a good retriever from a bad one. This
measures the corpus that can: `tools/make_hard.py` builds it, one answerable note per question,
and this prints what three retrievers do on it.

    python -m tools.make_hard --out /tmp/hard
    python -m tools.chunk_ablation --folder /tmp/hard

Three numbers, same questions, same k:

  chance      5 of the corpus's notes, picked at random: the recall a retriever that knows
              nothing gets, and the floor any real number has to beat
  document    BM25 over whole notes, which is the gate's arm C
  chunked     BM25 over 100-word windows of each note, mapped back to the note it came from,
              which is what the "chunk before indexing" prescription in the README asks for

The gap between chance and document is what the corpus can see. The gap between document and
chunked is what the prescription is worth on it, measured rather than asserted.
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from trueline_gate.bm25 import BM25  # noqa: E402
from trueline_gate.regress import snapshot  # noqa: E402
from trueline_gate.retrieval import Corpus, chunks  # noqa: E402

K = 5
CHUNK = 100


def recall_at(questions: list[dict], ranked: dict[str, list[str]], k: int = K) -> dict:
    hits, per = 0, {}
    for q in questions:
        gold = set(q["sources"])
        rank = next((i for i, d in enumerate(ranked[q["id"]][:k], 1) if d in gold), None)
        per[q["id"]] = rank
        hits += bool(rank)
    return {"recall": round(hits / len(questions), 3), "passed": hits, "n": len(questions),
            "per": per}


def measure(folder: Path, k: int = K) -> dict:
    questions = [json.loads(line) for line in
                 (folder / "questions.jsonl").read_text().splitlines() if line.strip()]
    state = Path(tempfile.mkdtemp(prefix="trueline-ablation-")) / "state"
    snap = snapshot(folder / "notes", state)
    corpus = Corpus(snap["dir"])
    n_docs = len(corpus.docs)

    # chance: five notes at random, seeded so the number is reproducible
    rng = random.Random(7)
    ranked_chance = {q["id"]: rng.sample([d.id for d in corpus.docs], k) for q in questions}

    # whole documents, the gate's arm C
    ranked_doc = {q["id"]: [d for d, _ in corpus.bm25.search(q["question"], k)] for q in questions}

    # 100-word windows, mapped back to the note each one came from
    pieces = chunks(corpus, CHUNK)
    index = BM25({f"{parent}#{i}": text for i, (parent, text) in enumerate(pieces)})
    ranked_chunk = {}
    for q in questions:
        seen: list[str] = []
        for piece, _ in index.search(q["question"], k * 4):
            parent = piece.split("#", 1)[0]
            if parent not in seen:
                seen.append(parent)
        ranked_chunk[q["id"]] = seen

    # how many notes carry the answer, which is what "no tie" means here
    answers = []
    for q in questions:
        answers.append(sum(1 for d in corpus.docs if q["answer"].lower() in d.text.lower()))

    lens = [len(d.text.split()) for d in corpus.docs]
    return {
        "folder": str(folder), "documents": n_docs, "questions": len(questions), "k": k,
        "chance": recall_at(questions, ranked_chance, k),
        "document": recall_at(questions, ranked_doc, k),
        "chunked": recall_at(questions, ranked_chunk, k),
        "notes_carrying_the_answer": {"min": min(answers), "max": max(answers),
                                      "mean": round(statistics.mean(answers), 2)},
        "note_words": {"median": int(statistics.median(lens)), "max": max(lens), "min": min(lens)},
        "chunk_words": CHUNK,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--folder", required=True, help="the folder tools.make_hard wrote")
    ap.add_argument("--k", type=int, default=K)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    m = measure(Path(a.folder).expanduser().resolve(), a.k)
    if a.json:
        print(json.dumps({key: (v if key not in ("chance", "document", "chunked")
                               else {kk: vv for kk, vv in v.items() if kk != "per"})
                          for key, v in m.items()}, indent=2))
        return 0
    print(f"\n{m['folder']}")
    print(f"  {m['documents']} notes, {m['questions']} questions, k={m['k']}")
    print(f"  notes carry the answer: {m['notes_carrying_the_answer']['min']} to "
          f"{m['notes_carrying_the_answer']['max']} (mean {m['notes_carrying_the_answer']['mean']}), "
          f"so no question is a tie")
    print(f"  note length: median {m['note_words']['median']} words, "
          f"{m['note_words']['min']} to {m['note_words']['max']}")
    print()
    print(f"  chance    recall@{m['k']} {m['chance']['recall']:.2f}  ({m['chance']['passed']}/{m['chance']['n']})")
    print(f"  document  recall@{m['k']} {m['document']['recall']:.2f}  ({m['document']['passed']}/{m['document']['n']})")
    print(f"  chunked   recall@{m['k']} {m['chunked']['recall']:.2f}  ({m['chunked']['passed']}/{m['chunked']['n']})  "
          f"{m['chunk_words']}-word windows")
    print()
    print(f"  the corpus separates chance from a retriever by "
          f"{m['document']['recall'] - m['chance']['recall']:+.2f} recall")
    print(f"  {m['chunk_words']}-word windows are worth "
          f"{m['chunked']['recall'] - m['document']['recall']:+.2f} recall on the same questions")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
