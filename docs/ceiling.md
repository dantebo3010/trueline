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

Two cautions about the "a ranking can decide" column, because it is easy to read as more than it
says. A question whose words match five notes or fewer has no more than five full matches, so
with k=5 the gold is in the top five unless a partial match outranks it; the column is therefore
close to structural, and what it really reports is that no partial match ever displaced the gold
on these corpora. And the count of matches is counted from words, not from answers: a note that
repeats a question's words without answering it counts as a match. The corpus in the next
section is the case where those two things come apart.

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

## A corpus where the answer is not a tie

Every corpus above is capped by its question set, so none of them can say whether this tool
tells a good retriever from a bad one. `tools/make_hard.py` builds the one that can. The model,
stated rather than fitted: 40 projects, each with a two-word name no other project shares; one
long note per project, about 900 words, holding the project's value for one field among ten
paragraphs of ordinary project-log prose; and one to six short notes per project, the shape of a
standup note, that name the same project and the same field and state no value. One note carries
each answer. What makes it hard is dilution: the long note says the field once in 900 words, a
short note says it once in 70, so a bag of words over whole documents prefers the short notes.

```console
$ python -m tools.make_hard --out /tmp/hard
hard corpus: 182 notes, 40 questions in /tmp/hard
$ python -m tools.chunk_ablation --folder /tmp/hard

/tmp/hard
  182 notes, 40 questions, k=5
  notes carry the answer: 1 to 1 (mean 1), so no question is a tie
  note length: median 74 words, 68 to 764

  chance    recall@5 0.03  (1/40)
  document  recall@5 0.60  (24/40)
  chunked   recall@5 0.93  (37/40)  100-word windows

  the corpus separates chance from a retriever by +0.57 recall
  100-word windows are worth +0.33 recall on the same questions
```

That is what the other corpora cannot show. The number separates a retriever that knows nothing
from one that does by 0.57, and it separates one segmentation from another by 0.33. The second
gap is the "chunk long notes before indexing" rule in the prescription table, measured instead
of assumed: the only difference between the last two rows is where the windows are cut, which is
why this is the first ablation here that isolates length.

**The question shape, and the family that fixes it.** Handed to `trueline init`, this corpus
used to produce 130 questions, of which 45 of the 65 scored ones were ties and the 20 a ranking
could decide all passed. That was not a defect in the corpus. The lexical family asks "what did
I write about X and Y" using the rarest words of a sentence, and those words give it only two
cases: unique to the note, which makes the question trivial, or shared with other notes, which
makes it a tie.

`qgen.py` now has a seventh family, `stated`, that asks for a value instead: "what is the
retention in the note about jetty hollow". It fires only where exactly one note states a number
for one field and subject, and where other notes discuss that subject without stating one, which
is the shape this corpus is built from. On the same corpus it adds 29 questions, and the effect
is the one that was missing:

| the corpus's generated question set | before | after |
|---|---|---|
| questions | 130 | 159 |
| scored by the lexical arm | 65 | 92 |
| in a tie wider than 5 notes | 45 | 58 |
| a ranking can decide | 20 | 34 |
| of those, passing | 20 | 29 |

Five questions a ranking can decide now fail. Before the family there were none, which is why
recall on this corpus could not tell a retriever from a coin. The family changes nothing on any
other corpus here: the demo, the quotes pair, the code, transcript and pdf fixtures, the team
notes and the 4,000-note wide corpus produce exactly the same questions, in the same order, with
the same ids and the same splits, because none of them states a value once and discusses it
elsewhere. A family that only fires where the corpus has the shape is the point; a family that
fired everywhere would change every number on the page to say the same thing.

## What to do with this

- **Before publishing a recall number, run this.** If the decidable subset is 1.00, the
  headline is a measure of ties, and a change to the retriever cannot move it.
- **Fix the question, not the retriever.** A question is answerable when its evidence is
  unique in the corpus: a reference number that appears once, a subject name no other note
  shares, a sentence no other note repeats. Where a corpus cannot supply that, report the
  decidable subset next to the headline instead of the headline alone, and look at
  `qgen.py`'s `stated` family for the shape that asks for a value rather than for words.
- **Raising k is not a fix.** At 10,000 notes 241 of 242 questions are in ties wider than five.
  The problem is the name space, and k only changes how often a coin lands your way.

## What this does not establish

It does not say the retriever is good. It says these question sets cannot distinguish a good
retriever from a lucky one, which is a different and narrower claim. A corpus built so that
each question has one answerable note is the way to measure the retriever itself, and this
repository does not have one: every corpus here was built to test the gate, not the ranking.
