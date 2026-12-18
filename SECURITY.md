# Security

Trueline reads a folder of documents and writes state next to where you run it. It makes no
network calls in the four gate verbs: no model, no telemetry, no update check. The optional
dense extra downloads an ONNX embedding model once and then runs offline.

## What it does with your files

- It reads the files under the folder you pass and writes nothing into that folder.
- It writes `baseline.json`, `questions.jsonl`, a manifest and a parsed corpus under the
  state directory (`.trueline/` by default), which you choose with `--state`.
- A baseline contains document ids, question text, expected answers taken verbatim from
  your notes, and per-question pass/fail. If your corpus is sensitive, treat a committed
  baseline as sensitive too: it quotes your notes.

## Reporting a problem

Open a private security advisory on this repository rather than a public issue. Include
what you ran, what happened, and the smallest corpus that reproduces it. If the problem is
that a baseline leaks more than the notes it quotes, that is a security issue and I want to
hear about it.
