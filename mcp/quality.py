"""What makes a handoff note useful to the person who imports it, and the checks that hold notes to it.

A useful note answers, for someone with none of the original context:
  TL;DR                what this is and where it stands, in two or three lines
  Current state        what works, what is broken, how to run or test it
  Decisions            each with why, and the alternative that was rejected
  Dead ends            what failed and why, so nobody repeats it
  Gotchas              versions, settings, environment quirks, exact error messages
  Next steps           concrete, pointing at files and functions
  Verified vs assumed  what was actually tested, and what was not
"""
from __future__ import annotations

import re

# key: (heading shown in the template, required?, pattern matching the start of a heading)
SECTIONS = {
    "tldr": ("TL;DR", True, r"tl\s*;?\s*dr\b|summary\b"),
    "state": ("Current state", True, r"current state\b|state\b|where (it|things) stands?\b"),
    "decisions": ("Decisions", True, r"(key )?decisions?\b"),
    "dead_ends": ("Dead ends", False, r"dead[ -]ends?\b|what did ?n[o']?t work\b|failed approaches\b"),
    "gotchas": ("Gotchas", False, r"gotchas?\b|pitfalls?\b|watch out\b"),
    "next": ("Next steps", True, r"next steps?\b|open questions\b|to ?do\b"),
    "verified": ("Verified vs assumed", False, r"verified\b|what was tested\b|tested\b"),
}
TEMPLATE_HEADINGS = [label for label, _, _ in SECTIONS.values()]

STATUSES = ("done", "in-progress", "abandoned")
_STATUS_ALIASES = {
    "done": "done", "complete": "done", "completed": "done", "finished": "done",
    "in-progress": "in-progress", "in progress": "in-progress", "inprogress": "in-progress", "wip": "in-progress",
    "ongoing": "in-progress", "partly done": "in-progress", "partial": "in-progress",
    "abandoned": "abandoned", "dropped": "abandoned", "cancelled": "abandoned", "canceled": "abandoned",
}

MIN_WORDS = 80
LONG_WORDS = 900
_TRANSCRIPT_LINE = re.compile(r"^\s*(\*\*|\[)?(user|human|assistant|claude|me|you)(\*\*|\])?\s*[:>]", re.IGNORECASE)
_HEADING = re.compile(r"^#{1,4}\s+(.+?)\s*#*\s*$", re.MULTILINE)
_REASON = re.compile(r"\b(because|since|so that|so we|to avoid|reason|why|instead of|rather than|over)\b|→|->|—|:",
                     re.IGNORECASE)
COMMIT = re.compile(r"^[0-9a-f]{7,40}$")
_STOPWORDS = {"a", "an", "the", "for", "of", "to", "in", "on", "and", "or", "with", "from", "into", "by", "at",
              "is", "are", "be", "this", "that", "it", "its", "via", "using", "how", "what", "about"}


def normalize_status(value: str) -> str | None:
    v = re.sub(r"[\s_]+", " ", (value or "").strip().lower())
    return _STATUS_ALIASES.get(v) or _STATUS_ALIASES.get(v.replace(" ", "-"))


def normalize_commit(value: str) -> str | None:
    v = (value or "").strip().lower()
    return v if COMMIT.match(v) else None


def sections(summary: str) -> dict[str, str]:
    """Body text of each recognised section, keyed as in SECTIONS."""
    found: dict[str, str] = {}
    matches = list(_HEADING.finditer(summary))
    for i, m in enumerate(matches):
        heading = re.sub(r"[*_`]", "", m.group(1)).strip().lower()
        body = summary[m.end(): matches[i + 1].start() if i + 1 < len(matches) else len(summary)].strip()
        for key, (_, _, pattern) in SECTIONS.items():
            if key not in found and re.match(pattern, heading):
                found[key] = body
                break
    return found


def check(summary: str, status: str | None, commit: str | None, files: list[str]) -> tuple[list[str], list[str]]:
    """(problems that must be fixed before sharing, suggestions that would make the note better)"""
    errors, warnings = [], []
    found = sections(summary)
    missing = [SECTIONS[k][0] for k in SECTIONS if SECTIONS[k][1] and k not in found]
    if missing:
        errors.append("Missing sections: " + ", ".join(missing) + ". Use these headings: "
                      + ", ".join(f"## {h}" for h in TEMPLATE_HEADINGS) + ".")
    if "tldr" in found and len(found["tldr"]) < 30:
        errors.append("The TL;DR is empty or too short: say in two or three lines what this is and where it stands.")
    if "next" in found and not found["next"].strip():
        errors.append("Next steps is empty: list concrete next steps, or write \"None: the work is finished.\"")
    if "decisions" in found and not found["decisions"].strip():
        errors.append("Decisions is empty: list each decision with why, or write \"None.\"")
    words = len(re.findall(r"\w+", summary))
    if words < MIN_WORDS:
        errors.append(f"The note is too thin ({words} words) to help someone with no context; aim for 200-500 words.")
    elif words > LONG_WORDS:
        warnings.append(f"The note is long ({words} words). Readers skim: aim for 200-500 words, details in the code.")
    if sum(1 for line in summary.splitlines() if _TRANSCRIPT_LINE.match(line)) >= 3:
        errors.append("This looks like a pasted conversation. Write a summary for a reader instead of a transcript.")
    if not status:
        errors.append(f"Set status to one of: {', '.join(STATUSES)}.")

    for key in ("dead_ends", "gotchas", "verified"):
        if key not in found:
            warnings.append(f"No \"{SECTIONS[key][0]}\" section: add one if there is anything to say "
                            "(it is what saves the next person the most time).")
    decisions = [ln for ln in found.get("decisions", "").splitlines() if ln.strip().startswith(("-", "*", "1", "2"))]
    if decisions and sum(1 for d in decisions if _REASON.search(d)) < len(decisions) / 2:
        warnings.append("Most decisions don't say why. Add the reason, and the alternative you rejected.")
    if not commit:
        warnings.append("No git commit recorded, so readers can't see what changed since the note was written.")
    if not files:
        warnings.append("No files listed: name the few files a reader should open first.")
    return errors, warnings


def similarity(a: str, b: str) -> float:
    """How alike two titles are (0 to 1), by their meaningful words."""
    wa = {w for w in re.findall(r"[a-z0-9]+", a.lower()) if w not in _STOPWORDS and len(w) > 1}
    wb = {w for w in re.findall(r"[a-z0-9]+", b.lower()) if w not in _STOPWORDS and len(w) > 1}
    if not wa or not wb:
        return 0.0
    return len(wa & wb) / len(wa | wb)
