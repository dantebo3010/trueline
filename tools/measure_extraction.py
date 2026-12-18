"""How good is the extraction, measured against poppler rather than assumed.

pdftotext is the reference: it is the tool everyone already trusts for PDF text. The
question is not whether pypdf matches it character for character, it is whether the
words that carry meaning survive, so the score is a token F1 over normalised words.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from trueline_gate.extract import extract  # noqa: E402

WORD = re.compile(r"[a-z0-9][a-z0-9'-]+")


def words(text: str) -> Counter:
    return Counter(WORD.findall(text.lower()))


def f1(a: Counter, b: Counter) -> float:
    overlap = sum((a & b).values())
    if not overlap:
        return 0.0
    precision = overlap / max(1, sum(a.values()))
    recall = overlap / max(1, sum(b.values()))
    return round(2 * precision * recall / (precision + recall), 3)


def measure(pdf: Path) -> dict:
    ours, status = extract(pdf)
    ref = subprocess.run(["pdftotext", "-q", str(pdf), "-"], capture_output=True, text=True).stdout
    wa, wb = words(ours), words(ref)
    return {"file": pdf.name, "status": status, "bytes": pdf.stat().st_size,
            "chars_ours": len(ours), "chars_pdftotext": len(ref),
            "words_ours": sum(wa.values()), "words_pdftotext": sum(wb.values()),
            "token_f1": f1(wa, wb),
            "recall_of_reference_words": round(sum((wa & wb).values()) / max(1, sum(wb.values())), 3)}


def main() -> None:
    pdfs = [Path(p) for p in sys.argv[1:]] or sorted(Path("/tmp").glob("*.pdf"))
    rows = [measure(p) for p in pdfs if p.exists()]
    Path("/tmp/extraction.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    for r in rows:
        print(f"{r['file'][:40]:<40} {r['status']:<5} chars {r['chars_ours']:>7} vs {r['chars_pdftotext']:>7}  "
              f"words {r['words_ours']:>6} vs {r['words_pdftotext']:>6}  F1 {r['token_f1']:.3f}  "
              f"recall {r['recall_of_reference_words']:.3f}")


if __name__ == "__main__":
    main()
