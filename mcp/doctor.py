"""Check that team-context works on this PC, and say how to fix whatever doesn't.

    py doctor.py                      (what /team-context:doctor runs)
    py doctor.py --skip-plugin-checks --repo-url <url> --clone-dir <dir> --python <cmd>   (tests, manual setups)

It changes nothing on its own. The one side effect is the server it starts to test: like every time the
plugin runs, that server pulls the team's notes into its own copy (~/.team-context/repo).
Exit code 0 when nothing failed (warnings allowed), 1 otherwise.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CLAUDE = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
PLUGIN_KEY = "team-context@team-context"
MIN_PYTHON = (3, 9)
TOKEN_IN_URL = re.compile(r"(://)[^/@\s]+@")

results: list[tuple[str, str, str, str]] = []


def report(state: str, name: str, detail: str = "", fix: str = ""):
    results.append((state, name, detail, fix))


def load_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def run(cmd: list[str], timeout: int = 60, env: dict | None = None) -> subprocess.CompletedProcess | None:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL,
                              env={**os.environ, "GIT_TERMINAL_PROMPT": "0", **(env or {})})
    except (OSError, subprocess.SubprocessError):
        return None


def last_line(text: str) -> str:
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    return TOKEN_IN_URL.sub(r"\1***@", lines[-1])[:200] if lines else "no details"


def settings_options() -> dict:
    """The plugin's settings: defaults from plugin.json, overridden by what the user entered."""
    manifest = load_json(ROOT / ".claude-plugin" / "plugin.json")
    opts = {k: v.get("default", "") for k, v in (manifest.get("userConfig") or {}).items() if isinstance(v, dict)}
    saved = load_json(CLAUDE / "settings.json").get("pluginConfigs", {}).get(PLUGIN_KEY, {})
    saved = saved.get("options", saved) if isinstance(saved, dict) else {}
    opts.update({k: v for k, v in saved.items() if isinstance(v, str) and v.strip()})
    return opts


# --------------------------------------------------------------------------- checks

def check_python(cmd: str):
    found = shutil.which(cmd)
    if not found:
        report("fail", "Python command", f"the plugin starts its server with `{cmd}`, which isn't found",
               "Install Python 3 from python.org (keep \"py launcher\" ticked), or run "
               "/plugin configure team-context@team-context and set Python command to one that works "
               "(python3 on macOS/Linux).")
        return
    r = run([found, "-c", "import sys; print('%d.%d.%d' % sys.version_info[:3])"], timeout=30)
    version = (r.stdout.strip() if r and r.returncode == 0 else "")
    parts = tuple(int(p) for p in version.split(".")[:2]) if re.fullmatch(r"\d+\.\d+\.\d+", version) else None
    if not parts:
        report("fail", "Python command", f"`{cmd}` didn't run Python ({last_line(r.stderr if r else '')})",
               "Point the plugin's Python command at a working Python 3: /plugin configure team-context@team-context.")
    elif parts < MIN_PYTHON:
        report("fail", "Python version", f"`{cmd}` is Python {version}",
               f"Install Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]} or newer.")
    else:
        report("ok", "Python", f"`{cmd}` is Python {version}")


def check_git():
    git = shutil.which("git")
    if not git:
        report("fail", "git", "git isn't installed or not on PATH", "Install Git for Windows (or git), then restart Claude.")
        return False
    r = run(["git", "--version"])
    report("ok", "git", (r.stdout.strip() if r else "found"))
    name = run(["git", "config", "user.name"])
    email = run(["git", "config", "user.email"])
    if not (name and name.stdout.strip()) or not (email and email.stdout.strip()):
        report("warn", "git identity", "git user.name or user.email isn't set",
               'Run: git config --global user.name "Your Name" and git config --global user.email you@company.com '
               "(notes still save, under a stand-in identity).")
    else:
        report("ok", "git identity", name.stdout.strip())
    return True


def check_plugin() -> str | None:
    """Installed version, enabled, auto-update. Returns the installed version."""
    entries = load_json(CLAUDE / "plugins" / "installed_plugins.json")
    entries = entries.get("plugins", entries).get(PLUGIN_KEY) or []
    if not entries:
        report("fail", "Plugin installed", "team-context isn't installed for this user",
               "In Claude Code: /plugin install team-context --marketplace dev-patel-ness/team-context")
        return None
    version = str(entries[0].get("version", "?"))
    report("ok", "Plugin installed", f"version {version} ({entries[0].get('scope', '?')} scope)")
    settings = load_json(CLAUDE / "settings.json")
    if settings.get("enabledPlugins", {}).get(PLUGIN_KEY) is False:
        report("fail", "Plugin enabled", "the plugin is installed but turned off",
               "Run /plugin, open Installed, choose team-context and enable it.")
    auto = (settings.get("extraKnownMarketplaces", {}).get("team-context", {}).get("autoUpdate")
            if isinstance(settings.get("extraKnownMarketplaces", {}).get("team-context"), dict) else None)
    if auto is None:
        auto = load_json(CLAUDE / "plugins" / "known_marketplaces.json").get("team-context", {}).get("autoUpdate")
    if auto:
        report("ok", "Auto-update", "on")
    else:
        report("warn", "Auto-update", "off: you won't get fixes automatically",
               "Run /plugin, open Marketplaces, choose team-context and turn on auto-update.")
    return version


def check_repo(url: str) -> bool:
    if not url:
        report("fail", "Notes repository", "no repository is configured",
               "Run /plugin configure team-context@team-context and set Notes repository.")
        return False
    if TOKEN_IN_URL.search(url):
        report("warn", "Notes repository URL", "the URL contains a user name or token",
               "Use the plain https URL and let git's credential manager sign you in.")
    r = run(["git", "ls-remote", "--heads", url], timeout=60)
    shown = TOKEN_IN_URL.sub(r"\1***@", url)
    if r is None or r.returncode:
        report("fail", "Repository access", f"can't reach {shown}: {last_line(r.stderr if r else 'timed out')}",
               "Accept the GitHub invite, then run `git clone " + shown + "` once in a terminal so git can "
               "sign in (Git Credential Manager remembers it). If you're offline, try again later.")
        return False
    report("ok", "Repository access", shown)
    return True


def rpc(method: str, mid: int | None, params: dict | None = None) -> str:
    msg = {"jsonrpc": "2.0", "method": method, **({"id": mid} if mid is not None else {}),
           **({"params": params} if params is not None else {})}
    return json.dumps(msg)


def check_server(cmd: str, env: dict) -> str:
    """Start the server like Claude Code does, list its tools and ask for its status. Returns the status text."""
    exe = shutil.which(cmd)
    if not exe:
        return ""
    lines = [
        rpc("initialize", 1, {"protocolVersion": "2025-06-18", "capabilities": {},
                              "clientInfo": {"name": "team-context-doctor", "version": "1"}}),
        rpc("notifications/initialized", None),
        rpc("tools/list", 2),
        rpc("tools/call", 3, {"name": "status", "arguments": {}}),
    ]
    try:
        proc = subprocess.run([exe, str(HERE / "server.py")], input="\n".join(lines) + "\n", capture_output=True,
                              text=True, encoding="utf-8", timeout=240, env={**os.environ, **env})
    except subprocess.TimeoutExpired:
        report("fail", "Server", "the server didn't answer within 4 minutes (a slow first clone, or a stuck sign-in?)",
               "Run `git clone <notes repository>` once in a terminal to finish signing in, then try again.")
        return ""
    except OSError as e:
        report("fail", "Server", f"couldn't start: {e}", "Check the Python command (see above).")
        return ""
    replies = {}
    for line in proc.stdout.splitlines():
        try:
            msg = json.loads(line)
        except ValueError:
            continue
        if isinstance(msg, dict) and "id" in msg:
            replies[msg["id"]] = msg
    init = replies.get(1, {}).get("result", {})
    if not init:
        report("fail", "Server", f"didn't start properly: {last_line(proc.stderr)}",
               "Send this output to the plugin maintainer.")
        return ""
    tools = [t.get("name") for t in replies.get(2, {}).get("result", {}).get("tools", [])]
    info = init.get("serverInfo", {})
    report("ok", "Server starts", f"{info.get('name')} {info.get('version')}, {len(tools)} tools")
    result = replies.get(3, {}).get("result", {})
    text = "".join(c.get("text", "") for c in result.get("content", []))
    if result.get("isError") or "Storage problem" in text or "Sync: FAILED" in text:
        detail = next((ln for ln in text.splitlines() if "problem" in ln or "FAILED" in ln), text[:200])
        report("fail", "Notes sync", detail, "Fix the repository access above; then run the doctor again.")
    else:
        notes = next((ln for ln in text.splitlines() if ln.startswith("Notes:")), "")
        report("ok", "Notes sync", notes.replace("Notes: ", "") or "OK")
    waiting = next((ln for ln in text.splitlines() if ln.startswith("Waiting to be sent")), "")
    if waiting:
        report("warn", "Unsent changes", waiting.replace("Waiting to be sent: ", ""),
               "They go out by themselves once the repository can be reached.")
    return text


def check_latest(installed: str | None, clone: Path):
    if not installed:
        return
    latest = load_json(clone / ".claude-plugin" / "plugin.json").get("version")
    if not latest:
        return
    def key(v):
        return tuple(int(x) for x in re.findall(r"\d+", str(v))[:3])
    if key(latest) > key(installed):
        report("warn", "Plugin version", f"{installed} installed, {latest} available",
               "Run /plugin marketplace update team-context, then /reload-plugins.")
    else:
        report("ok", "Plugin version", f"{installed} is the latest")


# --------------------------------------------------------------------------- main

def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--repo-url", help="notes repository (default: the plugin setting)")
    p.add_argument("--python", help="Python command (default: the plugin setting)")
    p.add_argument("--clone-dir", help="the server's notes copy (default: ~/.team-context/repo)")
    p.add_argument("--skip-plugin-checks", action="store_true", help="don't check the Claude Code plugin install")
    args = p.parse_args()

    opts = settings_options()
    py_cmd = args.python or opts.get("python_command") or "py"
    storage = (opts.get("storage") or "git").strip().lower()
    repo_url = args.repo_url or opts.get("repo_url", "")
    clone = Path(args.clone_dir) if args.clone_dir else Path.home() / ".team-context" / "repo"

    print(f"team-context doctor (Python {sys.version.split()[0]} running the check, storage: {storage})\n")
    check_python(py_cmd)
    has_git = check_git()
    installed = None if args.skip_plugin_checks else check_plugin()
    repo_ok = storage != "git" or (has_git and check_repo(repo_url))
    env = {"CTXSHARE_STORAGE": storage, "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    if opts.get("author_name"):
        env["CTXSHARE_AUTHOR"] = opts["author_name"]
    if repo_url:
        env["CTXSHARE_REPO_URL"] = repo_url
    if args.clone_dir:
        env["CTXSHARE_REPO_DIR"] = str(clone)
    if repo_ok and not any(s == "fail" and n.startswith("Python") for s, n, _, _ in results):
        check_server(py_cmd, env)
    if storage == "git":
        check_latest(installed, clone)

    marks = {"ok": "[ok]  ", "warn": "[warn]", "fail": "[FAIL]"}
    for state, name, detail, fix in results:
        print(f"{marks[state]} {name}: {detail}")
        if fix and state != "ok":
            print(f"        Fix: {fix}")
    fails = sum(1 for r in results if r[0] == "fail")
    warns = sum(1 for r in results if r[0] == "warn")
    print("\n" + ("Everything works." if not fails and not warns else
                  f"{fails} problem(s), {warns} warning(s)." if fails else f"Works, with {warns} warning(s)."))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
