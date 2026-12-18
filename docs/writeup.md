# A harness, an audit, and two negative results

**This is not a paper.** Four claims this project set out to make are already published. The
corpus-shape result is a replication of the fusion-tax analysis, not a discovery: that paper
already reports that fusion harm concentrates off the diagonal, in the queries only one retriever
covers, and that in the sparse-only quadrant dense-heavy fusion hurts 87 to 95% of queries with a
net loss of 0.14 to 0.37 nDCG. It also tests routing and concludes the decision is not predictable
enough from cheap features to exploit, which is the opposite of what a one-if-statement router
implies.

What is actually here: an audit of the field that says so out loud, two negative results, and a
harness that runs on any folder of notes for nothing and tells the owner what to use.

## What was already known, in one place

| Claim | Where it is already published |
|---|---|
| Rerankers prefer older passages on temporally evolving corpora | FRESCO, Findings of EMNLP 2026: "a consistent failure mode across existing re-rankers: a strong bias toward older, semantically rich documents". A version-aware pipeline writeup from August 2026 publishes the as-of filter, recency prior, rerank recipe. |
| Fusion can hurt, concentrated in queries only one retriever covers | The Fusion Tax (arXiv 2610.30612): dense-heavy fusion hurts 87 to 95% of sparse-only queries, net loss 0.14 to 0.37 nDCG. |
| BM25 is weak on dialogue | Structured Dialogue Refinement, Findings of ACL 2026; a LINE personal-memory study, arXiv 2608.27809. |
| Per-query routing works, and is hard to make predictable | R3AG (ACL 2026), LTRR (SIGIR 2026), MoR (EMNLP 2025), Retriever Portfolios (PMLR 2026), RAGCompass. The Fusion Tax also tests routing and finds it unreliable from cheap features. |
| Near-duplicates inflate retrieval evaluation | Webis, 2019 and 2020. |
| Retrieval benchmarks decay as the corpus and the world change | "Still Fresh?" (arXiv 2603.04532), "Retrieval Evaluation Under Temporal Drift in Technical Documentation" (Findings of EMNLP 2026), STALE (arXiv 2605.06527), StaleBench (arXiv 2611.19752). |

I looked for a question in this neighbourhood that the literature has not claimed. I did not find
one. The closest candidate was whether a personal-memory eval set rots as its corpus evolves, and
that is also published, twice in 2026.

## The two negative results

1. **Thread collapse makes retrieval worse.** The obvious fix for the recency bias, collapsing
   near-identical notes to their newest member, drops recall@5 from 0.12 to 0.08. It merges notes
   that only look alike, and the merge costs more than the recency gain buys.
2. **Showing the reranker the date changes nothing.** Writing the date into the passage it reads
   moved recall from 0.062 to 0.062, on both corpora. The bias is the training objective, not
   missing metadata, so the fix has to be structural.

Both are small, both are cheap to check, and both save the next person a week.

## What the router actually shows

Not that routing between retrievers works. It shows that **sending counting questions to a tool
beats any ranking arm**, on both corpora, exactly and by a wide margin: recall 0.02 at k=5 and 0.36
at k=200 for the rankers, 8 of 8 and 9 of 9 for the tool. The rest of the router's headline gain
comes from that one branch, not from choosing between dense and BM25. The Fusion Tax's finding
that cheap-feature routing is unreliable between retrievers stands, and this project does not
contradict it.

## Method

**Corpora.** Synthetic, so the numbers can be published without publishing anyone's life. Vault-S
level 1 is 553 documents and 35,681 tokens; level 2 adds a conversation log (613, 38,717); level 3
adds a work record (653, 39,580). A second corpus with a different shape (367 documents, five
belief threads, identifier-heavy short notes) is used for replication. A third family of seven
single-property corpora is used for the shape study.

**Questions.** 80, built mechanically. Every answer is a literal substring of the note the
question names, checked at build time; a question whose answer is not found is dropped rather
than softened. Twenty are sealed by hash with a digest, and the harness refuses to score them
without an explicit unseal.

**Arms.** Full context, dense (bge-small), BM25 written by hand, hybrid RRF, hybrid plus a
cross-encoder, that plus recency and thread collapse, and two agentic arms behind a one-line tool
protocol.

**Answer tier.** Extractive, no language model: pick the best sentence from the retrieved notes,
cite it, refuse below a threshold. Deterministic checks only. A hosted model would raise these
absolute numbers and change no arm ranking, because the answerer is identical across arms.

## Results

Recall@5 on the dev split, 24 questions for the slow arms, 60 for the sweep:

| Arm | Interface | recall@5 |
|---|---|---|
| B | dense top-k | 0.21 |
| C | BM25 | 0.38 |
| D | hybrid RRF | 0.38 |
| E | hybrid + rerank | 0.12 |
| E+ | hybrid + rerank + recency + thread collapse | 0.08 |

The corpus-size sweep, same questions, same arms:

| Level | Documents | Tokens | Dense | BM25 | Hybrid |
|---|---|---|---|---|---|
| L1 notes | 553 | 35,681 | 0.21 | 0.32 | 0.36 |
| L2 plus conversations | 613 | 38,717 | 0.21 | 0.07 | 0.19 |
| L3 plus work record | 653 | 39,580 | 0.21 | 0.07 | 0.19 |

Adding a conversation log took BM25 down 79% and left dense flat. That is the published dialogue
weakness showing up as a corpus-composition effect.

## The shape study: the fusion tax at corpus level

Seven corpora, one property varied at a time, same questions style, same k=5:

| Shape | Dense | BM25 | Hybrid | Fusion delta |
|---|---|---|---|---|
| baseline | 0.275 | 0.375 | 0.500 | **+0.125** |
| short notes | 0.300 | 0.350 | 0.300 | −0.050 |
| long notes | 0.350 | 0.350 | 0.350 | 0.000 |
| identifier-heavy | 0.200 | 0.475 | 0.300 | **−0.175** |
| low vocabulary overlap | 0.200 | 0.475 | 0.275 | **−0.200** |
| duplicate-heavy | 0.275 | 0.325 | 0.400 | +0.075 |
| keyword questions | 0.300 | 0.375 | 0.375 | 0.000 |

The answer is not note length, duplicates, or question phrasing. It is **how far apart the two
retrievers are**. The two shapes where BM25 led by 0.275 are the two where fusion cost 0.175 and
0.200; where the arms sat within 0.10 of each other, the delta ran from −0.05 to +0.125. Fusion is
a compromise, and a compromise is expensive exactly when one side is clearly right.

**Rule: measure dense and BM25 on your own questions first. If one leads the other by more than
about 0.15 recall@5, do not fuse; use the leader. Below that gap, fuse.** This is the fusion tax
restated as a corpus-level check, and the harness now performs it and prints the verdict with the
gap that decided it. It is a useful diagnostic; it is not a new finding.

## Mechanisms

- **Reranker.** Of 15 misses, 10 put an *older* note first, median 279 days. Writing the date into
  the passage changed recall not at all, 0.062 to 0.062, so the bias is the objective rather than
  missing metadata. Confirmed on the second corpus: 58% older, median 378 days, ablation flat.
- **BM25 and conversations.** At level 2, 3.7 of every top-five slots were conversation notes; chat
  lines are phrased like questions and match query phrasing. Stripping the speaker prefixes and
  indexing without stopwords recovered most of the loss, 0.066 to 0.115.
- **Counting.** Recall 0.02 at k=5 and 0.36 at k=200, with 65% of the needed notes reachable at all
  depth, so the failure is a top-k ceiling plus a representation gap. A counting tool that parses
  the filter and scans gets 8 of 8 exact; a tool-less agent refuses all eight.

## Cost, measured

Arm A reads 42,063 context tokens per question, hybrid 465, so full context costs about ninety
times the prefill for the same question. The seconds column in `results/cost.json` is derived from
a published CPU prefill range and labelled as derived; the tokens, retrieval and assembly times
are measured.

## What survives, at the strength the evidence supports

1. Do not rely on dense alone: BM25 matches identifiers that embeddings blur.
2. Measure the gap before fusing; above about 0.15 recall@5, do not fuse. This is the fusion tax
   as a corpus-level check, not a new result.
3. Do not chunk below the length of a note.
4. Do not add a reranker without solving recency, and do not assume a naive collapse solves it.
5. Strip conversational scaffolding at ingest.
6. Route counting to a tool. The evidence is for counting specifically, not for routing between
   retrievers in general.

## Limitations

Synthetic corpora throughout. An extractive answer tier, so absolute answer numbers are a floor.
Eighty questions, twelve to sixteen per family. Arm A's quality column needs a model. Two of the
six rules narrowed when a second corpus was used to test them, which is the process working.
