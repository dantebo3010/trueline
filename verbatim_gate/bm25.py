"""BM25, written out rather than imported.

Why hand-rolled: it is forty lines, it makes the lexical arm inspectable, and it
keeps the zero-dependency promise. k1 and b are the standard defaults and are
reported in the results file so a reader can see what was run.
"""
from __future__ import annotations

import math
import re
from collections import Counter

TOKEN = re.compile(r"[a-z0-9][a-z0-9'+#._-]*")


def tokenize(text: str) -> list[str]:
    return TOKEN.findall(text.lower())


class BM25:
    def __init__(self, docs: dict[str, str], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.ids = list(docs)
        self.tokens = {i: tokenize(t) for i, t in docs.items()}
        self.lens = {i: len(t) for i, t in self.tokens.items()}
        self.avg = (sum(self.lens.values()) / len(self.lens)) if self.lens else 0.0
        self.tf = {i: Counter(t) for i, t in self.tokens.items()}
        df = Counter()
        for t in self.tf.values():
            df.update(t.keys())
        n = len(self.ids)
        self.idf = {t: math.log(1 + (n - d + 0.5) / (d + 0.5)) for t, d in df.items()}

    def scores(self, query: str) -> dict[str, float]:
        q = tokenize(query)
        out = {}
        for i in self.ids:
            s = 0.0
            tf, ln = self.tf[i], self.lens[i] or 1
            for t in q:
                f = tf.get(t)
                if not f:
                    continue
                denom = f + self.k1 * (1 - self.b + self.b * ln / (self.avg or 1))
                s += self.idf.get(t, 0.0) * f * (self.k1 + 1) / denom
            out[i] = s
        return out

    def search(self, query: str, k: int = 10) -> list[tuple[str, float]]:
        sc = self.scores(query)
        return sorted(((i, s) for i, s in sc.items() if s > 0), key=lambda x: -x[1])[:k]
