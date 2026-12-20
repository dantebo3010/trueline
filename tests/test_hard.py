"""The corpus that is supposed to separate a retriever from chance, checked.

docs/ceiling.md says every corpus in this repository is at its tie ceiling, and that
tools/make_hard.py builds the one that is not. That claim is only worth something if the
corpus really has one answerable note per question and the three retrievers really separate,
so both are asserted here rather than described.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(*argv: str) -> str:
    r = subprocess.run([sys.executable, *argv], cwd=ROOT, capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        raise AssertionError(f"{' '.join(argv)} failed:\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}")
    return r.stdout


class HardCorpusTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = Path(tempfile.mkdtemp(prefix="trueline-hard-"))
        run("-m", "tools.make_hard", "--out", str(cls.tmp))
        cls.notes = cls.tmp / "notes"
        cls.questions = [json.loads(line) for line in
                         (cls.tmp / "questions.jsonl").read_text().splitlines() if line.strip()]

    def test_each_answer_sits_in_exactly_one_note(self) -> None:
        texts = [p.read_text().lower() for p in self.notes.glob("*.md")]
        for q in self.questions:
            carriers = sum(1 for t in texts if q["answer"].lower() in t)
            self.assertEqual(carriers, 1,
                             f"{q['id']} asks {q['question']!r} and {carriers} notes carry its answer; "
                             "a question with more than one carrier is a tie, which is the thing this "
                             "corpus exists to avoid")

    def test_the_three_retrievers_separate(self) -> None:
        body = json.loads(run("-m", "tools.chunk_ablation", "--folder", str(self.tmp), "--json"))
        self.assertEqual(body["questions"], 40)
        self.assertEqual(body["notes_carrying_the_answer"]["max"], 1)
        # the numbers docs/ceiling.md prints
        self.assertEqual(body["chance"]["recall"], 0.025)
        self.assertEqual(body["document"]["recall"], 0.5)
        self.assertEqual(body["chunked"]["recall"], 0.725)
        self.assertLess(body["chance"]["recall"], body["document"]["recall"])
        self.assertLess(body["document"]["recall"], body["chunked"]["recall"])

    def test_the_generated_question_set_is_still_tied(self) -> None:
        # the honest half of the finding: this corpus does not fix the generator's questions,
        # it shows where the generator stops. Pinned so the day it changes, the doc changes.
        body = json.loads(run("-m", "tools.ceiling", "--folder", str(self.notes), "--json"))
        self.assertEqual(len(body), 1)
        m = body[0]
        self.assertEqual(m["scored"], 65)
        self.assertEqual(m["tied"], 45)
        self.assertEqual(m["decided"], 20)
        self.assertEqual(m["decided_passed"], 20)


if __name__ == "__main__":
    unittest.main()
