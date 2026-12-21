import unittest

from trueline_gate.bm25 import BM25, tokenize


class TokenizeTests(unittest.TestCase):
    def test_accents_and_technical_terms(self):
        for text, expected in [
            ("café", ["cafe"]),
            ("cafe\u0301", ["cafe"]),
            ("Zürich", ["zurich"]),
            ("naïve résumé", ["naive", "resume"]),
            ("Node.js 1.5 C++.", ["node.js", "1.5", "c++"]),
            ("Café.", ["cafe"]),
        ]:
            with self.subTest(text=text):
                self.assertEqual(tokenize(text), expected)

    def test_unaccented_query_matches_without_indexing_fragments(self):
        index = BM25({"note": "A café in Zürich."})
        self.assertGreater(index.scores("cafe")["note"], 0)
        self.assertEqual(index.scores("z")["note"], 0)
