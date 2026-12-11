"""Scan the team's notes for secrets that slipped through (run by CI on every push that touches notes/).

    py scripts/scan_notes.py [folder]      (default: notes/)

Uses the same patterns that remove secrets before a note is saved: API keys, tokens, passwords,
private keys, connection strings with passwords. Also flags notes that are symlinks.
Exit code 1 with file:line for each finding. It never prints the secret itself.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import ctxshare  # noqa: E402

# Everything ctxshare redacts except email addresses, which aren't secrets by themselves.
PATTERNS = [(p, r) for p, r in ctxshare.REDACTIONS if r != "[email]"]


def scan(folder: Path) -> list[str]:
    findings = []
    for path in sorted(folder.rglob("*")):
        rel = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path
        if path.is_symlink():
            findings.append(f"{rel}: is a symlink (notes must be plain files)")
            continue
        if not path.is_file() or path.suffix not in (".md", ".json"):  # notes, and readers' feedback
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        lines = set()
        for pattern, replacement in PATTERNS:
            for m in pattern.finditer(text):
                if pattern.sub(replacement, m.group(0)) == m.group(0):
                    continue  # already redacted
                lines.add(text.count("\n", 0, m.start()) + 1)
        findings += [f"{rel}:{line}: looks like a secret" for line in sorted(lines)]
    return findings


def main() -> int:
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "notes"
    findings = scan(folder.resolve())
    if findings:
        print("Possible secrets in notes. Remove them, and rotate any real secret: it is in the git history.")
        print("\n".join(f"- {f}" for f in findings))
        return 1
    print(f"No secrets found in {folder}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
