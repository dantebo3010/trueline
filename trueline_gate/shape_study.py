"""Which property of a corpus decides whether fusion helps?

One factor at a time, everything else held fixed. For each shape: dense, BM25 and
hybrid on the same questions, and the fusion delta against the better single arm.
A positive delta means fusion earned its place; negative means it cost something.

    python -m trueline_gate.shape_study --root tests/shapes
"""
from __future__ import annotations

import argparse, json, subprocess
from pathlib import Path

from .eval import parse_questions, run


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="tests/shapes")
    ap.add_argument("--k", type=int, default=5)
    a = ap.parse_args()
    root = Path(a.root)
    manifest = json.loads((root / "manifest.json").read_text())
    rows = []
    for info in manifest:
        name = info["name"]
        vault = root / name
        corpus = Path(f"corpus-shape-{name}")
        qfile = root / f"{name}-questions.yaml"
        if not (corpus / "documents.jsonl").exists():
            subprocess.run(["python3", "-m", "trueline_gate.ingest", "--vault", str(vault),
                            "--out", str(corpus), "--level", "L1"], check=True,
                           stdout=subprocess.DEVNULL)
        qs = parse_questions(qfile)
        scores = {}
        for arm in ("B", "C", "D"):
            try:
                scores[arm] = run(corpus, qs, arm, a.k)["overall"]["recall@5"]
            except ImportError:
                scores[arm] = None
        best_single = max([v for k, v in scores.items() if k in ("B", "C") and v is not None] or [0])
        rows.append({"shape": name, "documents": info["documents"],
                     "note_words": info["note_words"], "id_frac": info["id_frac"],
                     "overlap": info["overlap"], "dup_frac": info["dup_frac"], "q_style": info["q_style"],
                     "dense": scores["B"], "bm25": scores["C"], "hybrid": scores["D"],
                     "fusion_delta": round((scores["D"] or 0) - best_single, 3)})
        print(f"{name:20} dense={scores['B']} bm25={scores['C']} hybrid={scores['D']} delta={rows[-1]['fusion_delta']:+.3f}")
    Path("results").mkdir(exist_ok=True)
    Path("results/shape-study.json").write_text(json.dumps({"k": a.k, "rows": rows}, indent=2), encoding="utf-8")
    print("written: results/shape-study.json")


if __name__ == "__main__":
    main()
