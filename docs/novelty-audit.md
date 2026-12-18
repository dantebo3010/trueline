# Novelty audit, 17 December 2026

The question: are the three headline claims in this project new? Read against the 2026
literature, not against my own confidence. Verdicts first, evidence after.

| Claim | Verdict |
|---|---|
| A cross-encoder reranker prefers older passages on a temporally evolving corpus | **Already known, named and benchmarked.** Not ours. |
| BM25 collapses when conversational text enters a corpus | **Known that BM25 underperforms on dialogue.** Our specific framing is narrower and only partly measured this way. |
| Per-query routing is the answer to fusion | **Already known, heavily published.** Not ours. |
| Redundancy-aware evaluation matters for near-duplicate corpora | **Known in IR since 2019.** Not ours, and on our corpora it changes nothing. |

## 1. Rerankers prefer older passages

FRESCO (Findings of EMNLP 2026) builds a benchmark of recency-seeking queries against
historical Wikipedia revisions and reports "a consistent failure mode across existing
re-rankers: a strong bias toward older, semantically rich documents". That is our finding,
with a name, a benchmark and a 2026 venue.

A practitioner write-up from August 2026 states the mechanism in one sentence: a cross-encoder
asked to judge relevance "will happily put the 2023 clause first, because it is relevant", and
reports VersionQA at 58% for naive RAG against 90% for a version-aware pipeline, whose recipe
is an as-of filter, then a recency prior, then a reranker. That is also our design rule, already
published, with a benchmark behind it.

What might still be ours: the ablation showing that writing the date into the passage changes
nothing, which rules out the "give the model metadata" fix. It is a small, useful negative
result, not a discovery.

## 2. BM25 and conversational text

"Structured Dialogue Refinement" (Findings of ACL 2026) reports BM25 retrieving "fewer than
half of the nuggets present in the gold dialogues" against a dense model. A retrieval-only case
study over one user's LINE history (arXiv 2608.27809, August 2026) compares BM25, dense and
linear hybrid over 22,329 chunks and 100 questions and sweeps 126 fusion configurations. That
is the same shape of study as ours, on the same kind of material, published four months ago.

What might still be ours: the mixed-corpus framing, where adding a conversation log to a notes
corpus halves BM25 while leaving dense flat, and stripping the speaker prefixes recovers most of
it. It is a mechanism measurement rather than a new capability, and it should be cited as
confirming their result rather than as a discovery.

## 3. Per-query routing

R3AG (ACL 2026), LTRR (SIGIR 2026), MoR (EMNLP 2025), Retriever Portfolios (PMLR 2026),
RAGRouter-Bench and RAGCompass all route queries to different retrievers, several of them with
learned routers. Our router is one if-statement. It is a demonstration that the effect is large
enough to be worth an if-statement, not a contribution.

## 4. Redundancy-aware metrics

The Webis group showed in 2019 and 2020 that content-equivalent near-duplicates inflate search
evaluation, and that discounting them changes rankings. Applying it to a personal vault is
sensible and unoriginal. Measured on our two corpora it changes nothing at all: plain recall and
redundancy-aware recall are identical to three decimals for dense, BM25 and hybrid, because our
question sets name one or two distinct notes rather than a duplicate cluster. That is a fact
about our eval, not a result about redundancy.

## What is actually ours

1. **The negative result.** Thread collapse, the obvious fix for the reranker's recency bias,
   makes things worse (0.12 to 0.08). A plausible fix that fails is worth publishing and is not
   in the papers above.
2. **The corpus-shape replication.** Fusion's advantage disappears on identifier-heavy, short-note
   corpora, where dense, BM25 and hybrid tie at 0.17. The fusion-tax literature argues fusion can
   hurt per query; this is the same effect at corpus level, measured.
3. **The harness.** Zero cost, offline, sealed split enforced in code, answers extracted from the
   note that contains them, cost per question measured, one command to point it at any folder.
   That is engineering and packaging, not research, and it is the part a stranger can actually use.

## The blunt version

Three of the four claims are rediscoveries of published work, and the fourth is a known IR result
applied to a new setting where it does not even fire. The project is worth doing as a portfolio
piece and as a harness other people can fork. It is not worth presenting as a novel finding, and
any writeup that does not cite FRESCO and VersionQA in the first paragraph would be dishonest.
