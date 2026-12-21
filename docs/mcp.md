# The MCP server

An agent that changes a chunker, an index or a corpus has no way to tell whether it just
made retrieval worse. This exposes four of the five verbs as MCP tools so it can check before it
opens a pull request.

```bash
pip install 'trueline-gate[mcp]'
trueline-mcp          # speaks MCP over stdio
```

Four tools, no model, no network, deterministic:

| tool | what it does |
|---|---|
| `trueline_init` | build the question set and store a baseline for a folder |
| `trueline_gate` | compare with the baseline; non-zero exit and a named cause when it got worse |
| `trueline_explain` | take one failing question apart: rank before, rank now, cause, fix |
| `trueline_run` | every arm the machine can run, one verdict, a prescription |

Each tool returns the CLI's own output, prefixed with one line saying whether it passed.
The server shells out to `python -m trueline_gate.cli`, so there is exactly one code path
and the MCP answer is the CLI answer. It is deliberately not a second implementation.

## Client configuration

**Claude Code** — a `.mcp.json` at the root of the project you want to gate:

```json
{
  "mcpServers": {
    "trueline": {
      "command": "trueline-mcp"
    }
  }
}
```

If `trueline-mcp` is not on the PATH the client sees (a virtualenv, for example), give the
interpreter and the module instead:

```json
{
  "mcpServers": {
    "trueline": {
      "command": "/path/to/venv/bin/python",
      "args": ["-m", "trueline_gate.mcp_server"]
    }
  }
}
```

**Cursor** — the same object in `~/.cursor/mcp.json` (global) or `.cursor/mcp.json` (this
project). **Anything else that speaks stdio MCP** — the command is `trueline-mcp`, or
`python -m trueline_gate.mcp_server`, and it takes no arguments and reads no environment
variables.

## A worked run

An agent changes the corpus, gates it, reads the failure, and asks what broke. This is
`python -m tools.mcp_demo`, which drives the real server over stdio with the real client
SDK, and the output below is its output, pasted unedited:

```text
tools: trueline_init, trueline_gate, trueline_explain, trueline_run

$ trueline_init demo/corpus-v1
init demo/corpus-v1: passed

$ trueline_gate demo/corpus-v2      # the corpus that moved
gate demo/corpus-v2: REGRESSED (exit 1)

trueline gate  demo/corpus-v2
  baseline 2026-12-18T12:15  61 docs  digest 61b4aec97a42
  now      110 docs  digest c21d92dc7c2e  (+50, -1)

  arm C  bm25           recall@5 1.00 -> 0.90   -0.10   FAIL
  latency  median 0.05 ms -> 0.06 ms  1.14x  (reported only)

  paired  arm C  1 broke, 0 recovered of 1 questions that changed state  p=0.500 (alpha 0.05)  not distinguishable from noise
  no dense baseline stored: run `trueline init --full` once on the model you trust, then gate --full compares against it

  3 counting answer(s) moved because the corpus grew, which is arithmetic, not a regression: 4 to 24 (20 added notes mention it), 9 to 15 (6 added notes mention it), 9 to 15 (6 added notes mention it)
  re-baseline deliberately if the new counts are the ones you want to hold

$ trueline_explain q-lexical-009 --folder demo/corpus-v2
explain q-lexical-009

trueline explain  q-lexical-009
  question  What did I write about legal and wants?
  answer    Log retention is 30 days, and legal wants 90.
  gold      d47be4111b3  'Log retention notes' (2024-02-27)
  baseline  pass  rank 1
  now       rank 7

  cause     near-duplicate dilution
  6 documents added since the baseline sit above the gold note and share 58%, 58%, 58% of their words with it
  fix       dedupe on ingest, keeping the newest copy of a near-identical note
  basis     measured: the ranking-time version of this fix was tried and failed: collapsing near-identical threads after ranking did not recover recall, so the fix has to happen before indexing
  source    a negative result from building this tool: collapsing near-identical threads after ranking did not recover recall

  ranked above the gold note:
```


What the agent learns from that: which questions broke, the mechanism, the fix, and the
evidence behind the fix. What it does not learn is whether the answer reads well, because
this tool does not look at answers; `trueline answers` is the separate verb for that, and
it is not exposed over MCP on purpose.

## Where it is listed

- The official MCP Registry: `io.github.phanindrasai27/trueline`, published from the `server.json` at the root of this repository. Search it at https://registry.modelcontextprotocol.io, or read the metadata directly:

  ```bash
  curl "https://registry.modelcontextprotocol.io/v0.1/servers?search=io.github.phanindrasai27/trueline"
  ```

- Glama: https://glama.ai/mcp/servers/phanindrasai27/trueline — the tool definitions and a quality score, and the MCP Inspector there runs the server without a local install.

Both read the PyPI package, so the version they describe is the version `pip install trueline-gate` gives you.

## Determinism

Two gates on the same corpus give the same verdict, the same questions and the same causes:
the question set is generated by rule with a fixed seed, the split is chosen by hash, and
nothing in the path samples or calls out. The only number that moves run to run is the
latency line, which is reported and never fails the gate.
