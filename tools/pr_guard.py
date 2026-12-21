"""The bar CONTRIBUTING.md states, checked on every pull request.

`tools/pr_guard.py` is run by `.github/workflows/contribution-guard.yml`, which posts what it
prints as a comment on the pull request and fails the check when the list is not empty.

Nothing here runs the pull request's code. The workflow reads the changed file names, the
pull request body and two copies of `pyproject.toml` through the API and passes them in as
text; this module only compares strings. That is what lets the workflow be a
`pull_request_target` job with a write token on a public repository: a stranger's pull request
can be described without being executed.

    python -m tools.pr_guard --files-from files.txt --body-file body.txt \
        --pyproject-base base.toml --pyproject-head head.toml

Exit 0 when nothing is missing, 1 when something is, and print the markdown for the comment.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

MARKER = "<!-- trueline-guard -->"

# Files whose change means the tool behaves differently. Tests are excluded by prefix: a
# change under tests/ is not a behaviour change, it is the evidence for one.
BEHAVIOUR_PREFIXES = ("trueline_gate/", "scripts/")
BEHAVIOUR_FILES = ("trueline",)
TEST_PREFIX = "tests/"
# Files that state a number a command in this repository prints.
NUMBER_FILES = ("README.md",)
NUMBER_PREFIXES = ("fixtures/",)
# A pull request body that shows one of these has a command in it, which is what a number
# needs to be checkable. Deliberately loose: this asks for evidence, it does not grade it.
COMMAND_HINTS = ("trueline ", "python -m tools.", "python3 -m tools.", "make ", "pip install")


def read_list(path: Path) -> list[str]:
    return [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def dependencies(text: str) -> list[str]:
    """The `[project]` dependencies, from the file's text.

    Parsed by hand rather than with tomllib because the oldest supported interpreter is 3.10,
    and this file is imported by a test that runs on it. The array in this repository is a
    single line; a multi-line one is still handled by the non-greedy match.
    """
    project = re.search(r"(?ms)^\[project\]\s*$(.*?)(?=^\[|\Z)", text)
    if not project:
        return []
    block = re.search(r"(?ms)^dependencies\s*=\s*\[(.*?)\]", project.group(1))
    if not block:
        return []
    return [part.strip().strip("\"'") for part in block.group(1).split(",") if part.strip()]


def has_command(body: str) -> bool:
    if "```" in body:
        return True
    return any(hint in body for hint in COMMAND_HINTS)


def findings(files: list[str], body: str, base_pyproject: str, head_pyproject: str) -> list[tuple[str, str]]:
    """What this pull request is missing, as (title, what to do) pairs."""
    changed = set(files)
    behaviour = [f for f in files
                 if (f.startswith(BEHAVIOUR_PREFIXES) or f in BEHAVIOUR_FILES)
                 and not f.startswith(TEST_PREFIX)]
    out: list[tuple[str, str]] = []

    if behaviour and not any(f.startswith(TEST_PREFIX) for f in files):
        named = ", ".join(f"`{f}`" for f in behaviour[:3])
        more = f" and {len(behaviour) - 3} more" if len(behaviour) > 3 else ""
        out.append((
            "A test for the behaviour change",
            f"{named}{more} changed and nothing under `tests/` did. A behaviour change comes "
            "with a test that would fail without it. If this is a refactor with no behaviour "
            "behind it, say so in the description and explain what makes it worth merging.",
        ))

    if behaviour and "CHANGELOG.md" not in changed:
        out.append((
            "A CHANGELOG line",
            "There is no `CHANGELOG.md` change. Say what moved and, if a figure moved, the "
            "command that printed the new one.",
        ))

    added = [d for d in dependencies(head_pyproject) if d not in dependencies(base_pyproject)]
    if added:
        out.append((
            "A dependency on the fast path",
            f"`[project] dependencies` gains {', '.join(f'`{d}`' for d in added)}. The fast "
            "path has to install on a bare interpreter with nothing else present, so a new "
            "dependency goes behind an extra in `[project.optional-dependencies]` and the pure "
            "path keeps working and stays tested against it.",
        ))

    numbers = [f for f in files if f in NUMBER_FILES or f.startswith(NUMBER_PREFIXES)]
    if numbers and not has_command(body):
        named = ", ".join(f"`{f}`" for f in numbers[:3])
        out.append((
            "The command behind the number",
            f"{named} changed and the description shows no command. Every figure in this "
            "repository is supposed to be one a command prints; paste the command you ran and "
            "what it printed, in the description or as a comment here.",
        ))

    return out


def render(items: list[tuple[str, str]]) -> str:
    lines = [MARKER, "**What this pull request is missing**", ""]
    for title, detail in items:
        lines.append(f"- **{title}.** {detail}")
    lines += [
        "",
        "<sub>Checked against `CONTRIBUTING.md` by `tools/pr_guard.py`. Push a commit and this "
        "comment updates itself; it is not a review, and it does not replace one.</sub>",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Check a pull request against CONTRIBUTING.md")
    ap.add_argument("--files-from", required=True, help="file with one changed path per line")
    ap.add_argument("--body-file", required=True, help="the pull request description")
    ap.add_argument("--pyproject-base", required=True, help="pyproject.toml at the base commit")
    ap.add_argument("--pyproject-head", required=True, help="pyproject.toml at the pull request head")
    a = ap.parse_args(argv)

    items = findings(
        read_list(Path(a.files_from)),
        Path(a.body_file).read_text(encoding="utf-8"),
        Path(a.pyproject_base).read_text(encoding="utf-8"),
        Path(a.pyproject_head).read_text(encoding="utf-8"),
    )
    if items:
        sys.stdout.write(render(items))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
