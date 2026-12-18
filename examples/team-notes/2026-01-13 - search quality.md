---
date: 2026-01-13
tags: [search]
---

# Search quality, where we are

Recall at five on our own question set is 0.86. The misses are mostly recent notes: a note
written this week is competing against four years of older notes with similar words.

We are not adding a reranker yet. First we want a baseline we can gate in CI, so a change
to chunking or indexing cannot quietly make it worse. That is the current project.
