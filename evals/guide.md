# Filling the 80 questions

Two hours, one sitting, no code running. This is the part of the project that cannot be automated, because it is the part that defines what "correct" means.

## The shape of a question

```yaml
  - id: q001
    family: pinpoint
    question: what did I write the night the power went out
    sources: [d1a2b3c4d5]
    answerable: true
    answer_notes: a dated entry about that night, and the two weeks after it
    as_of: 2026-12-17
```

- `sources` is the note id, or several. Get them with `make ids GREP=power`.
- `answer_notes` is the expected answer in a few words. It is for you and for the judge calibration, not published.
- `as_of` is the date the question is asked from. Use today for all of them in v1.

## Rules that keep the numbers honest

1. **Write from memory first, then check the note.** If you look at the vault while writing the question, you will phrase it the way the note is phrased, and lexical search will look better than it is.
2. **Every question names its sources.** Without that you can score answers but not retrieval, and retrieval is the subject.
3. **The last 30 ids are the test split.** Fill them, then stop touching them.
4. **Never edit a question after seeing a score.** Write v2 instead.
5. **Unanswerable questions have no sources.** The right behaviour is a refusal, and that is scored separately.

## What each family is for

| Family | Write questions that... | Example shape |
|---|---|---|
| pinpoint | have one home note, found by a detail only that note contains | "what did I write the night the power went out" |
| current_belief | ask what you think now, about something you wrote twice | "what do I think about moving cities now" |
| superseded | an older note answers confidently and wrongly | "am I running three times a week, or did I drop it" |
| aggregation | need a count or a list across many notes | "how many runs did I skip in November" |
| multi_hop | need two notes joined | "who is my flatmate and what did we decide about the deposit" |
| unanswerable | ask something you know is not written down | "what did the doctor say about my back" |

## Checking it

```bash
make questions
```

It refuses to pass until all 80 are filled, every source id exists in the corpus, and every family has its full count. That refusal is deliberate: an eval that half-parses is worse than one that stops.
