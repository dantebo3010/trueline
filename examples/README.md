# A real corpus, and what the tool says about it

`team-notes/` is twelve hand-written notes from a small engineering team: a deploy
checklist, a postmortem, a pricing decision, a retry policy, a hiring plan, and so on. No
synthetic generation, no special formatting, no dates in the prose that the tool needs.
Regenerate it with `python -m tools.make_example`.

```console
$ trueline init --folder examples/team-notes
trueline init  examples/team-notes
  12 documents, 27 questions (23 dev, 4 sealed, split 7de8288ed0c4)
  arm C  recall@5 0.92   11/12 pass
  arm A  recall@5 0.75   9/12 pass
  baseline stored in .trueline/baseline.json, digest 34aad2e33f01
```

27 questions from 12 notes, and the baseline itself is not perfect: 0.92, one question the
corpus cannot answer. That is normal and worth saying out loud, because a gate against a
perfect baseline can only catch a fall from perfect.

## Unchanged: it passes, and says why

```console
$ trueline gate --folder examples/team-notes
trueline gate  examples/team-notes
  baseline 2026-12-18T14:54  12 docs  digest 34aad2e33f01
  now      12 docs  digest 34aad2e33f01  (+0, -0)

  arm C  bm25           recall@5 0.92 -> 0.92   +0.00   ok
  latency  median 0.06 ms -> 0.06 ms  1.04x  (reported only)

  paired  arm C  no question changed state
  note: the baseline was built from this exact corpus, so nothing has moved.

  no regression: every dev question that passed still passes
```

## A note copied in: it passes, and the numbers say why that is fine

Copy `2025-11-25 - retry policy.md` to a new dated file, so the same text is indexed twice
under two dates:

```console
$ trueline gate --folder /tmp/ex2
trueline gate  /tmp/ex2
  baseline 2026-12-18T14:54  12 docs  digest 34aad2e33f01
  now      13 docs  digest 9da85672056f  (+1, -0)

  arm C  bm25           recall@5 0.92 -> 1.00   +0.08   ok

  paired  arm C  0 broke, 1 recovered of 1 questions that changed state  p=1.000 (alpha 0.05)  not distinguishable from noise

  no regression: every dev question that passed still passes
```

Recall went **up**: the question that was failing now finds the text twice. A threshold that
only looks at drops would call this fine, and it is fine here. On a corpus with more
competing notes the same duplication dilutes instead, which is the failure the demo corpus
and `tools/show_gap.py` demonstrate at 4,000 documents.

The point of the pair is that the tool reports what happened rather than what was expected,
including when the answer is "this change helped".
