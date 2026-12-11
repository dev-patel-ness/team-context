"""Health report for the team's notes: what helps, what's stale, what needs fixing.

    py scripts/notes_report.py                       this checkout (run `git pull` first)
    py scripts/notes_report.py ~/.team-context/repo  the plugin's own, always-synced copy
    py scripts/notes_report.py --out report.md       write the report to a file

Reads the notes and readers' feedback from a local copy of the repository. Changes nothing.
"""
from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "mcp"))
import quality  # noqa: E402
from stores import GitStore, now  # noqa: E402

STALE_DAYS = 180       # a note this old that nobody rated is probably not being used
QUIET_DAYS = 60        # in-progress work not updated for this long has probably stalled
RATINGS = ("helpful", "outdated", "wrong")


def tally(feedback):
    return {k: sum(1 for f in feedback if f["rating"] == k) for k in RATINGS}


def age_days(t) -> int:
    return int((now() - t).total_seconds() // 86400) if t else 9999


def line(n) -> str:
    return f"`#{n['id']}` {n['title']} ({n['author']}, {n['project'] or '-'}, {(n['updated_at'] or n['created_at']):%Y-%m-%d})" \
        if (n["updated_at"] or n["created_at"]) else f"`#{n['id']}` {n['title']} ({n['author']})"


def build(repo: Path) -> str:
    store = GitStore(repo, url=None)
    notes = store._enrich(store._notes(), store._notes())
    for n in notes:
        n["tally"] = tally(n["feedback"])
        n["errors"] = [] if n["summarizer"] == "offline" else \
            quality.check(n["summary"], n["status"], n["commit"], n["files"])[0]
    live = [n for n in notes if not n["replaced_by"]]
    rated = [n for n in live if n["feedback"]]
    totals = {k: sum(n["tally"][k] for n in live) for k in RATINGS}

    out = [f"# Team notes report, {dt.date.today():%Y-%m-%d}", "",
           f"{len(notes)} notes in {len({n['project'] for n in notes})} projects by "
           f"{len({n['author'] for n in notes})} people. {len(notes) - len(live)} replaced by newer notes. "
           f"{len(rated)} of {len(live)} live notes have feedback: "
           + ", ".join(f"{totals[k]} {k}" for k in RATINGS) + ".", ""]

    def section(title, items, why):
        out.extend([f"## {title}", "", why, ""])
        out.extend([f"- {line(n)}" + (f": {extra}" if extra else "") for n, extra in items] or ["- None."])
        out.append("")

    bad = [(n, ", ".join(f"{k} x{n['tally'][k]}" for k in RATINGS if n["tally"][k])
            + next((f"; latest comment: \"{f['comment'][:150]}\"" for f in sorted(
                n["feedback"], key=lambda f: f["at"] or now(), reverse=True) if f["comment"]), ""))
           for n in live if n["tally"]["outdated"] + n["tally"]["wrong"] > n["tally"]["helpful"]]
    section("Needs attention: readers say it's outdated or wrong", bad,
            "Ask the author to update it, or share a newer note that replaces it.")
    section("Needs attention: missing what a reader needs",
            [(n, "; ".join(e.split(". Use these")[0] for e in n["errors"])) for n in live if n["errors"]],
            "Written before the note template, or too thin. The author can rewrite it with /team-context:share-session.")
    section("Automatic summaries", [(n, "") for n in live if n["summarizer"] == "offline"],
            "Lists of prompts exported with tools/ctxshare.py. Replace them with real notes when the work comes up again.")
    section(f"Possibly unused: older than {STALE_DAYS} days and never rated",
            [(n, "") for n in live if age_days(n["updated_at"] or n["created_at"]) > STALE_DAYS and not n["feedback"]],
            "Check whether they still describe the code; delete or replace them if not.")
    section(f"Stalled: in progress, no update for {QUIET_DAYS} days",
            [(n, "") for n in live if n["status"] == "in-progress"
             and age_days(n["updated_at"] or n["created_at"]) > QUIET_DAYS],
            "Ask the author whether the work is done, abandoned, or still going, and update the status.")
    best = sorted([n for n in live if n["tally"]["helpful"]], key=lambda n: -n["tally"]["helpful"])[:5]
    section("Most helpful", [(n, f"helpful x{n['tally']['helpful']}") for n in best],
            "Good examples of what a useful note looks like.")

    out += ["## By project", "", "| Project | Notes | Live | In progress | Helpful | Outdated or wrong | Last update |",
            "|---|---|---|---|---|---|---|"]
    for project in sorted({n["project"] for n in notes}, key=str.lower):
        ns = [n for n in notes if n["project"] == project]
        lv = [n for n in ns if not n["replaced_by"]]
        last = max((n["updated_at"] or n["created_at"] for n in ns if n["updated_at"] or n["created_at"]), default=None)
        out.append(f"| {project or '-'} | {len(ns)} | {len(lv)} | {sum(n['status'] == 'in-progress' for n in lv)} | "
                   f"{sum(n['tally']['helpful'] for n in lv)} | "
                   f"{sum(n['tally']['outdated'] + n['tally']['wrong'] for n in lv)} | "
                   f"{last:%Y-%m-%d} |" if last else "| - |")
    return "\n".join(out) + "\n"


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("repo", nargs="?", default=str(ROOT), help="local copy of the notes repository")
    p.add_argument("--out", help="write the report to this file instead of printing it")
    args = p.parse_args()
    repo = Path(args.repo).expanduser().resolve()
    if not (repo / "notes").is_dir():
        print(f"No notes/ folder in {repo}.")
        return 1
    report = build(repo)
    if args.out:
        Path(args.out).write_text(report, encoding="utf-8")
        print(f"Wrote {args.out}")
    else:
        print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
