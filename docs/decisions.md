# Decisions, and what they cost

Four constraints came from the owner before day one, and each one changed the build.

1. The name is Trueline.
2. The repo stays private until it is built and he is sure of it. Nothing from his vault leaves the machine at any stage.
3. It must cost him nothing.
4. It must be built so other people want to fork it and run it on their own notes.

## Zero cost, and what that rules out

| Layer | Choice | Why | Cost |
|---|---|---|---|
| Embeddings | `BAAI/bge-small-en-v1.5`, 384 dims, CPU | 130 MB, fast on two cores, good enough to rank a few hundred notes | $0 |
| Lexical | BM25 in `trueline_gate/bm25.py`, 40 lines | no dependency, inspectable, and it is the arm that wins on names and dates | $0 |
| Fusion | reciprocal rank fusion, k=60 | standard, one function | $0 |
| Rerank | `cross-encoder/ms-marco-MiniLM-L-6-v2`, CPU | 90 MB, ~30 pairs/sec on two cores | $0 |
| Vector store | numpy dot product | a few hundred vectors do not need an index | $0 |
| Answer + judge model | a local GGUF through llama.cpp or ollama, OpenAI-compatible endpoint | see below | $0 |
| Hosting | GitHub Codespaces, private repo | he has no personal laptop; a browser is enough | $0 within the GitHub Free quota |
| Data | never leaves the machine | no hosted API sees a single note | $0 |

**Rejected: free-tier hosted APIs.** They exist. The Gemini API free tier covers Flash and Flash-Lite models at zero cost per token as of December 2026. But free-tier content may be used to improve the provider's products, which is a direct conflict with "nothing of his personal data may leave". A fork can point `TRUELINE_LLM_URL` at any OpenAI-compatible endpoint, paid or free, but the default has to be local.

**Rejected: GitHub Models.** Retired on 30 July 2026, so it is not an option at all.

## The compute wall, stated honestly

Local CPU inference is slow, and pretending otherwise would produce a plan that cannot be run. One published two-thread benchmark from December 2026 (aitoollabs.dev, ten Q4_K_M models, 2 threads):

| Model | Generation | Peak RAM | 20-question sanity |
|---|---|---|---|
| Qwen 3.5 2B | 9.1 tok/s | 1.5 GB | 14/20 |
| Gemma 4 E2B | 7.1 tok/s | 3.9 GB | 18/20 |
| SmolLM3 3B | 6.2 tok/s | 2.3 GB | 16/20 |
| Qwen 3.5 4B | 4.2 tok/s | 3.2 GB | 19/20 |

Default: **Gemma 4 E2B**, because 18/20 at 7.1 tok/s is the best quality per second that fits an 8 GB Codespace. Swap it in `configs/models.yaml` if a fork has a GPU.

Prompt processing is the real bottleneck, not generation: 12 to 19 tok/s on these sizes means a 1,500-token context costs 80 to 120 seconds before the first output token. That is why the grid is tiered.

## The tiers, and why the grid shrank

| Tier | What runs | Model calls | Wall time | Where it runs |
|---|---|---|---|---|
| 0 | ingest, census, BM25, dense, hybrid, rerank, all retrieval metrics | 0 | minutes | any laptop or Codespace |
| 1 | answers + judge on a stratified 24-question subset, arms A to E | 168 | 3 to 4 h | one Codespace session, resumable |
| 2 | agentic arms F and G on the same 24 questions, 6 turns max | 144 to 288 | 2 to 4 h | overnight |

The full 80 questions x 7 arms x 3 levels grid is 1,680 answers, which is 30+ hours of CPU. That is not a project, it is a hostage situation. So:

- **Retrieval metrics run on all 80 questions, every arm, every level.** They need no language model at all, and they are the part that answers question 1 and question 3.
- **Answer quality runs on 24 questions, four per family.** That is enough for a per-family read, and it is stated as a limitation rather than hidden.
- Every run is resumable: results are cached per (arm, level, question, prompt hash) in `results/cache/`, so an interrupted Codespace costs nothing.

## What this changes from the plan PDF

| Was | Now | Why |
|---|---|---|
| under $25 | $0 | his constraint |
| paid judge, calibrated | local judge plus deterministic checks first | no paid calls allowed |
| 80 questions x 7 arms x 3 levels answered | retrieval on all, answers on 24 | CPU inference speed |
| public repo from day one | private until he says otherwise, then a public harness with a synthetic vault | his constraint |

The honest limitation this creates: a 2B local model caps absolute answer accuracy. The comparison between interfaces stays valid because the answer model is fixed across arms, which is the thing the experiment measures.

## What the real numbers say, measured 17 Dec 2026

The vault is private, so this is a sample rather than the full census: Twenty notes plus four root documents, fetched read-only and measured, with nothing copied out of the sandbox and no file names reproduced here.

| Sample | Chars | Tokens (words x 1.33) |
|---|---|---|
| 20 notes from the imported archive | 29,941 | 7,263 |
| the longest single note (a yearly review) | 23,259 | 5,926 |
| three dated journal entries | 4,283 | 1,067 |
| average note | 1,497 | 363 (median 499 chars) |

Extrapolating at 363 tokens per note for 177 notes gives about 64k tokens, and the distribution is heavily skewed: three of the twenty notes held 70% of the characters. Add the dated journal, the yearly review, daily notes and quotes, and level 1 lands around **75k to 85k tokens**. Add his 450 messages to an agent (101,166 chars, about 25k tokens) and the agent's replies (328,593 chars, about 82k tokens) and level 2 lands near **180k**.

Two consequences, both of which change the experiment:

1. **Level 1 fits in a 128k context window.** Full context is runnable at level 1, which is exactly the comparison the project exists to make. Level 2 needs a 200k window or a map step; level 3 does not fit.
2. **On a zero-cost stack, context is not free in time.** At the measured 12 to 19 tok/s prompt processing of a 2-thread CPU, an 80k-token prompt costs roughly 70 to 110 minutes per question before the first output token. Retrieval at k=5 is a 1,500-token prompt, about 80 to 120 seconds. So the crossover this project reports is a quality-against-latency curve, not just a quality-against-dollars one, and full context can only be sampled on a handful of questions rather than the full set.

That second point is the most useful thing to come out of day one, and it is a direct result of the zero-cost constraint rather than a limitation to apologise for.

Before this repo is made public, this measured section either moves to a private results file or keeps only the aggregates above. No note text and no file names ship.
