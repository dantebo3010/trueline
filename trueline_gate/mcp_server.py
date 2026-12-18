"""An MCP server over the four verdict verbs, so a coding agent can gate its own change.

This is a thin layer, on purpose: every tool here runs `python -m trueline_gate.cli` as a
subprocess, so there is exactly one code path and the MCP answer is the CLI answer. A
subprocess rather than an in-process call because the server writes its JSON-RPC to stdout
and the CLI prints to stdout too; redirecting streams inside the server would put the
protocol frames in the same buffer as the answer. Nothing here adds a model, a network
call, or a second implementation of the gate.

Run it with:

    pip install 'trueline-gate[mcp]'
    trueline-mcp                  # speaks MCP over stdio

Client configuration for Claude Code, Cursor and anything else standard is in
docs/mcp.md.
"""
from __future__ import annotations

import subprocess
import sys
from typing import Any

from . import __version__


def _server_class():
    """The SDK, or a message that names the extra rather than a traceback."""
    try:  # mcp 2.x
        from mcp.server.mcpserver import MCPServer
        return MCPServer
    except ImportError:
        pass
    try:  # mcp 1.x
        from mcp.server.fastmcp import FastMCP
        return FastMCP
    except ImportError:
        raise SystemExit("trueline-mcp needs the mcp extra: pip install 'trueline-gate[mcp]'")


_Server = _server_class()

server = _Server(
    name="trueline",
    version=__version__,
    instructions=(
        "Gate a retrieval corpus before and after a change. `trueline_gate` compares the "
        "corpus with a stored baseline and exits non-zero when retrieval got worse, naming "
        "the cause; `trueline_explain` takes one failing question apart. Everything runs "
        "locally with no model and no key, and the output is identical to the CLI's."
    ),
)


def _run(argv: list[str]) -> dict[str, Any]:
    """Run the CLI as a subprocess and return what a shell would have shown.

    A subprocess rather than an in-process call on purpose: the MCP server writes its own
    JSON-RPC to stdout, and the CLI prints to stdout too. Redirecting global streams inside
    the server process would put the protocol frames in the same buffer as the answer, so
    the boundary is a real one. The code path is still exactly one: `python -m
    trueline_gate.cli`, the same entry point the console script uses.
    """
    proc = subprocess.run([sys.executable, "-m", "trueline_gate.cli", *argv],
                          capture_output=True, text=True)
    output = (proc.stdout or "").strip()
    err = (proc.stderr or "").strip()
    if err:
        output = f"{output}\n{err}".strip()
    return {"exit_code": proc.returncode, "output": output}


def _render(result: dict[str, Any], headline: str, verdict: bool = True) -> str:
    if not verdict:
        return f"{headline}\n\n{result['output']}"
    code = result["exit_code"]
    if code == 0:
        outcome = "passed"
    elif code == 1:
        outcome = "REGRESSED (exit 1)"
    else:
        # 2 is a usage or configuration error: nothing was graded, so calling it a failure
        # would tell an agent the retrieval got worse when the run never happened
        outcome = f"REFUSED (exit {code}), nothing was graded: fix the invocation"
    return f"{headline}: {outcome}\n\n{result['output']}"


@server.tool(description="Build the question set and store a baseline for a corpus folder.")
def trueline_init(folder: str, state: str = ".trueline", full: bool = False) -> str:
    argv = ["--state", state, "init", "--folder", folder]
    if full:
        argv.append("--full")
    return _render(_run(argv), f"init {folder}")


@server.tool(description=(
    "Compare a corpus with its stored baseline. Exits non-zero and names the cause when "
    "retrieval got worse, which is the check to run after changing a chunker, an index or "
    "the corpus itself."))
def trueline_gate(folder: str, state: str = ".trueline", full: bool | None = None,
                  baseline_ref: str | None = None, sample: int = 0) -> str:
    """Gate a folder. `full` is the same tri-state the CLI has: None is auto, which gates
    every arm the machine can run, so the MCP answer and the CLI answer are the same run."""
    argv = ["--state", state, "gate", "--folder", folder]
    if full is True:
        argv.append("--full")
    elif full is False:
        argv.append("--fast")
    if baseline_ref:
        argv += ["--baseline-ref", baseline_ref]
    if sample:
        argv += ["--sample", str(sample)]
    return _render(_run(argv), f"gate {folder}")


@server.tool(description="Take one failing question apart: rank before, rank now, the cause, the fix.")
def trueline_explain(question_id: str, folder: str, state: str = ".trueline") -> str:
    return _render(_run(["--state", state, "explain", question_id, "--folder", folder]),
                   f"explain {question_id}", verdict=False)


@server.tool(description="Run every retrieval arm the machine can run, with one verdict and a prescription.")
def trueline_run(folder: str, state: str = ".trueline", full: bool = False) -> str:
    """The arms and their numbers. This is a look, not a decision: no verdict field, and the
    exit status of `run` is not reported as one. Use `trueline_gate` to decide."""
    argv = ["--state", state, "run", "--folder", folder]
    if full:
        argv.append("--full")
    out = _run(argv)
    return _render(out, f"run {folder}", verdict=False)


def main() -> None:
    server.run("stdio")


if __name__ == "__main__":
    main()
