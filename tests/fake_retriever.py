"""A retriever the tests can point the gate at, with no framework installed."""


class FakeRetriever:
    """Returns documents in the order it was given, so a test can be exact."""

    def __init__(self, ranking=None):
        self.ranking = ranking or []
        self.calls = 0

    def search(self, query, k=10):
        self.calls += 1
        return [(d, float(len(self.ranking) - i)) for i, d in enumerate(self.ranking[:k])]


class GoldFirst:
    """A perfect retriever: reads the gold id out of the question and returns it first."""

    def __init__(self, gold_by_question):
        self.gold = gold_by_question

    def search(self, query, k=10):
        gold = self.gold.get(query)
        return [(gold, 1.0)] if gold else []


def make_empty():
    return FakeRetriever([])
