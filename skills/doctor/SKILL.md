---
name: doctor
description: Check that the team-context plugin works on this PC (Python, git, plugin install, repository access, the MCP server and note syncing) and explain how to fix each problem. Use when team-context tools are missing or failing, or when the user asks to check the team-context setup.
---

Run the team-context doctor and help the user fix whatever it finds.

## 1. Run it

Run this, trying the next line only if the previous one fails because the command isn't found:

```
py "${CLAUDE_PLUGIN_ROOT}/mcp/doctor.py"
python3 "${CLAUDE_PLUGIN_ROOT}/mcp/doctor.py"
python "${CLAUDE_PLUGIN_ROOT}/mcp/doctor.py"
```

If none of them runs, Python isn't installed or not on PATH, and that's why the plugin's server can't start. Tell the user to install Python 3 from python.org (on Windows, keep "py launcher" ticked), then restart Claude Code. Stop there.

The doctor changes nothing on its own. It may take a minute while it reaches GitHub.

## 2. Report

- If it ends with "Everything works", say so in one line, with the plugin version and the number of notes.
- Otherwise list each `[FAIL]`, then each `[warn]`, in plain words: what's wrong, and the fix it gives. Problems first, most important first.
- If the server works but this session has no `team-context` tools, the session started before the fix: tell the user to run `/reload-plugins` or start a new session.

## 3. Offer to help

Offer to do the fixes that can be done from here, one at a time, and only after the user says yes: for example setting the git user name, or running the `git clone` that lets git sign in. Fixes in Claude Code's own menus, such as `/plugin configure` or turning on auto-update, are for the user to do: tell them exactly where to click. Don't change settings files yourself.
