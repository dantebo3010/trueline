# What a recall number can reach

A recall@5 number is only a measurement of retrieval if the corpus can tell the right note
from the others. When more documents contain every content word of a question than there are
places in the top five, the gold note is in a tie, and no ranking can decide it: the retriever
returns five of the tied documents and the question becomes a coin flip weighted by how many
are tied. A headline recall number that counts those questions is partly a measurement of how
many ties the corpus happens to have.

`python -m tools.ceiling --folder <corpus>` counts them. For every question the lexical arm
scores, it counts the documents that contain all of the question's content words, where a
content word is a word of four letters or more that is not a question word (the same
definition `trueline_gate/answers.py` uses to pick the sentence an answer comes from). A
question whose match count is above 5 is in a tie. A question whose match count is 5 or below
is one a ranking can decide.

```console
$ python -m tools.ceiling --folder demo/corpus-v1
demo/corpus-v1
  61 documents, 56 questions, 27 scored by the lexical arm
  recall@5 0.93
  in a tie wider than 5 notes: 5 of 27 questions (3 passed, which is luck rather than ranking)
  a ranking can decide: 22 questions, 22 passed (1.00)
  expected recall@5 if every tie broke at random: 0.89
     12 notes match  What did I write about answer and asked?
     12 notes match  What did I write about both and pager?
```

## Every corpus in this repo, measured

Run at the commit that fixed the tokenizer (see the CHANGELOG). "A ranking can decide" is the
column that says whether the headline number is about retrieval.

| corpus | documents | scored | recall@5 | in a tie > 5 | a ranking can decide | recall on those |
|---|---|---|---|---|---|---|
| `demo/corpus-v1` | 61 | 27 | 0.93 | 5 | 22 | 1.00 |
| `fixtures/quotes` | 24 | 11 | 1.00 | 0 | 11 | 1.00 |
| `fixtures/quotes-imported` | 72 | 26 | 1.00 | 0 | 26 | 1.00 |
| `fixtures/code` | 6 | 5 | 1.00 | 0 | 5 | 1.00 |
| `fixtures/transcripts` | 3 | 3 | 1.00 | 0 | 3 | 1.00 |
| `fixtures/pdf` | 2 | 2 | 1.00 | 0 | 2 | 1.00 |
| `examples/team-notes` | 12 | 11 | 1.00 | 0 | 11 | 1.00 |
| wide, 4,000 notes | 4,000 | 242 | 0.57 | 204 | 38 | 1.00 |
| wide, 10,000 notes | 10,000 | 242 | 0.25 | 241 | 1 | 1.00 |

Read the last two columns together. On every corpus in this repository, every question a
ranking can decide already passes. The recall number is lower than 1.00 exactly where the
question set is in a tie, and no retriever can close that gap, because there is nothing in the
question to rank by.

## The two ties, and where each comes from

**The demo corpus reuses sentences.** `demo/make_demo.py` composes 61 notes from a pool of 12
filler sentences, so a lexical question built from one of them ("what did I write about answer
and asked") is asked about 12 notes at once. Five of the 27 scored questions are built from a
reused sentence. Three of those five pass, which is the tie breaking their way rather than the
ranking doing anything.

**The wide corpus reuses subject names.** `tools/make_wide.py` builds a subject name from 24
adjectives and 24 nouns, which is 576 distinct names, and asks for `notes // 4` subjects: 250
at the 1,000 notes the docstring describes, 1,000 at 4,000 notes, 2,500 at 10,000. Its
docstring states the invariant it needs, "so no two subjects share a retrieval target", and
above 576 subjects that stops being true. At 4,000 notes a question's two anchor words match
4 to 36 notes; at 10,000 notes 241 of the 242 scored questions match more than five. That is
the whole of the 0.57 and the 0.25: it is the name space, not the ranking.

This matters for what the repository says about itself. The gate warns when a baseline's own
recall is below half, on the reasoning that a gate with no headroom cannot see a fall. The wide
corpus trips that warning, and the cause is not that retrieval is hard on it: it is that 204 of
its 242 questions are coin flips. The warning is right about the consequence and wrong about
the cause, which is worth knowing before trusting it on someone else's corpus.

## What to do with this

- **Before publishing a recall number, run this.** If the decidable subset is 1.00, the
  headline is a measure of ties, and a change to the retriever cannot move it.
- **Fix the question, not the retriever.** A question is answerable when its evidence is
  unique in the corpus: a reference number that appears once, a subject name no other note
  shares, a sentence no other note repeats. Where a corpus cannot supply that, report the
  decidable subset next to the headline instead of the headline alone.
- **Raising k is not a fix.** At 10,000 notes 241 of 242 questions are in ties wider than five.
  The problem is the name space, and k only changes how often a coin lands your way.

## What this does not establish

It does not say the retriever is good. It says these question sets cannot distinguish a good
retriever from a lucky one, which is a different and narrower claim. A corpus built so that
each question has one answerable note is the way to measure the retriever itself, and this
repository does not have one: every corpus here was built to test the gate, not the ranking.
