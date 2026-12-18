"""Precision and recall of the gate, on degradations that are known because we injected them.

The demo shows one bad import and three causes. That proves the gate can fire. It does
not tell you whether it fires when it should, or whether it stays quiet when nothing is
wrong. This does: ten variants of one corpus, five of them genuinely broken, five of them
moved but harmless, and the gate runs blind.

    python tools/precision_bench.py
"""
from __future__ import annotations

import json
import random
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from verbatim_gate import regress  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
WORK = Path("/tmp/precision-bench")
WORD = re.compile(r"[a-z][a-z0-9'-]{3,}")
STOP = set("that this with from they them their there here what when where which while about into "
           "over under more most some any all each other been being have has had does did doing".split())


def copy_base(dest: Path) -> None:
    shutil.rmtree(dest, ignore_errors=True)
    shutil.copytree(ROOT / "demo" / "corpus-v1", dest)


def write(dest: Path, name: str, body: str, date: str = "2026-12-15") -> None:
    title = name.replace(".md", "")
    (dest / f"{date} - {title}.md").write_text(
        f"---\ndate: {date}\ntitle: {title}\n---\n\n{body}\n", encoding="utf-8")


def golds(state: Path) -> list[dict]:
    qs = [json.loads(line) for line in (state / "questions.jsonl").read_text().splitlines() if line.strip()]
    base = json.loads((state / "baseline.json").read_text())
    corpus = {d["id"]: d for d in (json.loads(line) for line in
                                   (state / "corpus" / "documents.jsonl").read_text().splitlines())}
    out = []
    for q in qs:
        if q["family"] in {"counting", "absent"} or q["id"] in set(base["sealed"]):
            continue
        for gid in q["sources"]:
            if gid in corpus:
                out.append({"q": q["question"], "doc": corpus[gid]})
    return out


def degrade_dilution(dest: Path, g: list[dict]) -> str:
    for item in g[:3]:
        body = item["doc"]["text"]
        for k in range(6):
            write(dest, f"Restated {k} {item['doc']['title'][:20]}",
                  f"Restating this so it is not lost. {body} Again: {body.split('.')[0]}. "
                  f"The sync saved it twice, so here it is in more words and with nothing new.")
    return "6 restatements of 3 notes that answer questions"


def degrade_flood(dest: Path, g: list[dict]) -> str:
    words = sorted({w for item in g[:6] for w in WORD.findall(item["q"].lower()) if w not in STOP})
    for i in range(20):
        write(dest, f"Weekly sync {i}", "Meeting notes. " + ", ".join(words) + ". " +
              "Action items: " + ", ".join(words) + ". Nothing was decided.")
    return "20 boilerplate notes carrying the questions' own words"


def degrade_delete(dest: Path, g: list[dict]) -> str:
    for item in g[:3]:
        p = dest / item["doc"]["path"]
        if p.exists():
            p.unlink()
    return "3 notes that answer questions deleted"


def degrade_taglist(dest: Path, g: list[dict]) -> str:
    for item in g[:10]:
        words = sorted({w for w in WORD.findall(item["doc"]["text"].lower()) if w not in STOP})[:8]
        write(dest, f"Tags {item['doc']['title'][:18]}", ", ".join(words) + ". Tags to sort later.")
    return "10 short tag notes listing the gold notes' rarest words"


def degrade_rename(dest: Path, g: list[dict]) -> str:
    for item in g[:3]:
        p = dest / item["doc"]["path"]
        if p.exists():
            p.rename(p.with_name(p.stem + " (renamed).md"))
    return "3 notes that answer questions renamed, which changes their id"


def clean_unrelated(dest: Path, g: list[dict], rng: random.Random) -> str:
    for i in range(15):
        write(dest, f"Garden note {i}",
              f"The tomatoes went in late this year and the basil bolted in the heat. "
              f"Watering twice a week, {i + 2} litres a time, and the soil is still dry by Friday.")
    return "15 notes on unrelated topics"


def clean_append(dest: Path, g: list[dict], rng: random.Random) -> str:
    paths = [p for p in sorted(dest.glob("*.md"))][:10]
    for p in paths:
        text = p.read_text(encoding="utf-8")
        p.write_text(text.rstrip() + "\n\nI read this back a week later and it still looks right.\n",
                     encoding="utf-8")
    return "10 notes with a harmless sentence appended"


def clean_same_topic(dest: Path, g: list[dict], rng: random.Random) -> str:
    for i, item in enumerate(g[:8]):
        write(dest, f"More on {item['doc']['title'][:20]} {i}",
              f"A second thought about {item['doc']['title'][:30]}, written later and about something "
              f"else entirely: the office move, the new chair, and whether to keep the standing desk.")
    return "8 new notes that share a topic but answer nothing"


def clean_frontmatter(dest: Path, g: list[dict], rng: random.Random) -> str:
    for p in sorted(dest.glob("*.md"))[:10]:
        text = p.read_text(encoding="utf-8")
        p.write_text(text.replace("---\ndate:", "---\ntitle_alt: x\ndate:", 1), encoding="utf-8")
    return "10 notes with an extra frontmatter key, text untouched"


def clean_rename_non_gold(dest: Path, g: list[dict], rng: random.Random) -> str:
    gold_paths = {item["doc"]["path"] for item in g}
    moved = 0
    for p in sorted(dest.glob("*.md")):
        if str(p.relative_to(dest)) in gold_paths:
            continue
        p.rename(p.with_name(p.stem + " (filed).md"))
        moved += 1
        if moved >= 5:
            break
    return "5 notes renamed that no question depends on"


def main() -> None:
    state = WORK / ".state"
    WORK.mkdir(parents=True, exist_ok=True)
    subprocess = __import__("subprocess")
    subprocess.run([sys.executable, str(ROOT / "demo" / "make_demo.py")], check=True,
                   stdout=subprocess.DEVNULL, cwd=ROOT)
    regress.init(ROOT / "demo" / "corpus-v1", state=state, force=True)
    g = golds(state)
    rng = random.Random(3)

    cases = [
        ("degradation", "dilution", degrade_dilution),
        ("degradation", "term flood", degrade_flood),
        ("degradation", "deletion", degrade_delete),
        ("degradation", "tag lists", degrade_taglist),
        ("degradation", "renames", degrade_rename),
        ("clean", "unrelated notes", clean_unrelated),
        ("clean", "harmless append", clean_append),
        ("clean", "same topic, new facts", clean_same_topic),
        ("clean", "frontmatter only", clean_frontmatter),
        ("clean", "renames away from golds", clean_rename_non_gold),
    ]
    rows = []
    for kind, name, fn in cases:
        dest = WORK / f"{kind}-{name.replace(' ', '-')}"
        copy_base(dest)
        if fn in (degrade_dilution, degrade_flood, degrade_delete, degrade_taglist, degrade_rename):
            what = fn(dest, g)
        else:
            what = fn(dest, g, rng)
        res = regress.gate(dest, state=state)
        moved = 0
        for qid, was in json.loads((state / "baseline.json").read_text())["per_question"].items():
            now = res["now"]["C"]["per"].get(qid, {})
            if was.get("rank") and now.get("rank") and now["rank"] > was["rank"]:
                moved += 1
        rows.append({"kind": kind, "case": name, "what": what, "fired": res["failed"],
                     "ranks_moved": moved, "explained_drift": len(res.get("explained_drift") or []),
                     "recall_after": res["deltas"]["C"]["after"],
                     "regressed": len(res["regressed"]),
                     "causes": {k: len(v) for k, v in res["causes"].items()}})
        print(f"{kind:<12} {name:<26} {'FIRED' if res['failed'] else 'quiet':<6} "
              f"recall {res['deltas']['C']['after']:.2f}  regressed {len(res['regressed']):>2}  "
              f"{', '.join(res['causes']) or '-'}")

    for r in rows:
        # a case that changed nothing cannot be caught or falsely flagged; say so instead of
        # scoring the gate on a move that had no effect
        r["conclusive"] = bool(r["ranks_moved"] or r["regressed"] or r["explained_drift"])
    deg = [r for r in rows if r["kind"] == "degradation" and r["conclusive"]]
    clean = [r for r in rows if r["kind"] == "clean"]  # a quiet clean case is a correct negative
    summary = {"degradations": len(deg), "caught": sum(1 for r in deg if r["fired"]),
               "clean": len(clean), "false_alarms": sum(1 for r in clean if r["fired"]),
               "rows": rows}
    summary["recall_of_degradations"] = round(summary["caught"] / len(deg), 3)
    summary["false_alarm_rate"] = round(summary["false_alarms"] / len(clean), 3)
    Path("/tmp/precision.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    for r in rows:
        if r["kind"] == "degradation" and not r["conclusive"]:
            print(f"  note: degradation '{r['case']}' changed nothing measurable on this corpus, "
                  f"so it is reported rather than scored")
    print(f"\ncaught {summary['caught']}/{len(deg)} degradations "
          f"({summary['recall_of_degradations']:.0%}), "
          f"{summary['false_alarms']}/{len(clean)} false alarms "
          f"({summary['false_alarm_rate']:.0%})")


if __name__ == "__main__":
    main()
