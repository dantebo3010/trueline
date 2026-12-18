"""End-to-end proof: an MCP client gates a corpus, sees the failure, and reads the cause.

This is the demonstration the README and docs/mcp.md quote. It runs the real server over
stdio with the real client SDK, on the demo corpus, and prints exactly what an agent gets
back.

    python -m tools.mcp_demo
"""
from __future__ import annotations

import asyncio
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "demo" / ".verbatim-mcp-demo"


async def demo() -> None:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "verbatim_gate.mcp_server"],
        env=None,
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            print("tools:", ", ".join(t.name for t in tools.tools))

            def text(result) -> str:
                return "\n".join(getattr(c, "text", "") for c in result.content)

            r = await session.call_tool("verbatim_init", {"folder": "demo/corpus-v1", "state": str(STATE)})
            print("\n$ verbatim_init demo/corpus-v1")
            print(text(r).splitlines()[0] if text(r) else "")

            r = await session.call_tool("verbatim_gate", {"folder": "demo/corpus-v2", "state": str(STATE)})
            out = text(r)
            print("\n$ verbatim_gate demo/corpus-v2      # the corpus that moved")
            for line in out.splitlines()[:14]:
                print(line)

            failing = None
            for line in out.splitlines():
                if line.strip().startswith("q-"):
                    failing = line.split()[0]
                    break
            if failing:
                r = await session.call_tool("verbatim_explain",
                                            {"question_id": failing, "folder": "demo/corpus-v2",
                                             "state": str(STATE)})
                print(f"\n$ verbatim_explain {failing} --folder demo/corpus-v2")
                for line in text(r).splitlines()[:16]:
                    print(line)


if __name__ == "__main__":
    subprocess.run([sys.executable, "demo/make_demo.py"], cwd=ROOT, check=True,
                   stdout=subprocess.DEVNULL)
    asyncio.run(demo())
