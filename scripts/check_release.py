"""Release checks for the team-context plugin (run by CI, and before you push).

    py scripts/check_release.py                 manifests, versions, changelog
    py scripts/check_release.py --base <ref>    also: plugin code changed since <ref> => version must be bumped

Exit code 1 with a list of problems if anything is wrong.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
# Files that ship in the plugin: changing any of them needs a version bump so installed copies update.
PLUGIN_CODE = re.compile(r"^(skills/|\.claude-plugin/|mcp/(server|stores|quality|mcp_stdio|doctor)\.py$|"
                         r"mcp/schema\.sql$|tools/ctxshare\.py$)")
problems: list[str] = []


def load(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        problems.append(f"{path.relative_to(ROOT)}: not valid JSON ({e})")
        return {}


def check_manifests() -> str:
    plugin = load(ROOT / ".claude-plugin" / "plugin.json")
    market = load(ROOT / ".claude-plugin" / "marketplace.json")
    version = str(plugin.get("version", ""))
    if plugin.get("name") != "team-context":
        problems.append("plugin.json: name must be team-context")
    if not SEMVER.match(version):
        problems.append(f"plugin.json: version {version!r} is not MAJOR.MINOR.PATCH")
    for key, opt in (plugin.get("userConfig") or {}).items():
        for field in ("type", "title", "description"):
            if not isinstance(opt, dict) or not opt.get(field):
                problems.append(f"plugin.json: userConfig.{key} has no {field}")
    server = (plugin.get("mcpServers") or {}).get("team-context") or {}
    if "${CLAUDE_PLUGIN_ROOT}/mcp/server.py" not in server.get("args", []):
        problems.append("plugin.json: the team-context MCP server must run ${CLAUDE_PLUGIN_ROOT}/mcp/server.py")
    entries = [p for p in market.get("plugins", []) if p.get("name") == "team-context"]
    if len(entries) != 1 or entries[0].get("source") != "./":
        problems.append("marketplace.json: needs exactly one team-context entry with source \"./\"")
    if entries and "version" in entries[0]:
        problems.append("marketplace.json: don't set version here; plugin.json is the only source of the version")
    return version


def check_server_version(version: str):
    m = re.search(r'^VERSION = "([^"]+)"', (ROOT / "mcp" / "server.py").read_text(encoding="utf-8"), re.M)
    if not m or m.group(1) != version:
        problems.append(f"mcp/server.py: VERSION is {m.group(1) if m else 'missing'}, plugin.json says {version}")


def check_skills():
    for skill in sorted((ROOT / "skills").iterdir()):
        md = skill / "SKILL.md"
        if not md.is_file():
            problems.append(f"skills/{skill.name}: no SKILL.md")
            continue
        head = md.read_text(encoding="utf-8").split("---")
        front = head[1] if len(head) > 2 else ""
        for field in ("name", "description"):
            if not re.search(rf"^{field}:\s*\S", front, re.M):
                problems.append(f"skills/{skill.name}/SKILL.md: front matter has no {field}")


def check_changelog(version: str):
    log = ROOT / "CHANGELOG.md"
    text = log.read_text(encoding="utf-8") if log.exists() else ""
    if not re.search(rf"^## {re.escape(version)}\b", text, re.M):
        problems.append(f"CHANGELOG.md: no \"## {version}\" entry")


def check_bump(base: str, version: str):
    def git(*args):
        return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    if not base or set(base) == {"0"} or git("cat-file", "-e", f"{base}^{{commit}}").returncode:
        print(f"(no usable base {base!r}: skipping the version-bump check)")
        return
    # Compare with the working tree, not just HEAD, so it also works before you commit;
    # in CI the tree is clean and this is the same as base..HEAD.
    files = (git("diff", "--name-only", base).stdout.splitlines()
             + git("ls-files", "--others", "--exclude-standard").stdout.splitlines())
    changed = sorted({f for f in files if PLUGIN_CODE.match(f)})
    if not changed:
        return
    old = git("show", f"{base}:.claude-plugin/plugin.json")
    try:
        old_version = json.loads(old.stdout).get("version") if old.returncode == 0 else None
    except ValueError:
        old_version = None
    if old_version == version:
        problems.append(f"plugin code changed ({', '.join(changed[:5])}{'...' if len(changed) > 5 else ''}) "
                        f"but the version is still {version}: bump it in plugin.json, mcp/server.py and "
                        "CHANGELOG.md, or installed copies won't update")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--base", default="", help="git ref to compare with, e.g. origin/main or a commit")
    args = p.parse_args()
    version = check_manifests()
    check_server_version(version)
    check_skills()
    check_changelog(version)
    check_bump(args.base.strip(), version)
    if problems:
        print("Release check failed:")
        print("\n".join(f"- {x}" for x in problems))
        return 1
    print(f"Release check passed for version {version}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
