---
id: "9bb661fc"
title: "Build team-context: a Claude Code plugin for sharing session notes"
author: "dev-patel-ness"
project: "team-context"
branch: "main"
created_at: "2026-12-10T08:51:00+00:00"
updated_at: "2026-12-10T08:51:00+00:00"
summarizer: "claude-session"
files: [".claude-plugin/plugin.json", ".claude-plugin/marketplace.json", "skills/share-session/SKILL.md", "skills/import-context/SKILL.md", "mcp/server.py", "mcp/stores.py", "mcp/mcp_stdio.py", "mcp/test_two_users.py", "mcp/install.py", "mcp/docker-compose.yml", "tools/ctxshare.py", "README.md"]
tags: ["claude-code", "plugin", "mcp", "git", "context-sharing"]
---
# Build team-context: a Claude Code plugin for sharing session notes

## Goal
Let teammates reuse each other's Claude Code session context instead of paying to rebuild it. Each person shares a short handoff note per session, and anyone can load teammates' notes into a new session. It must be simple for several people to install, and must not need a Claude API key.

## Outcome
Done up to step 2 of 3. A Claude Code plugin (v0.2.1) lives in the private repo `dev-patel-ness/team-context`. It's installed on one PC with auto-update on. Next is the two-person test.

## Key decisions
- **Share summaries, never raw transcripts.** A 6 MB session becomes about 1k tokens.
- **The session's own Claude writes the note**, so no API key is needed. The user approves the draft before `share_note` runs.
- **Git storage by default.** Notes are `notes/<project>/*.md`, each change is one commit, and the server keeps its own clone in `~/.team-context/repo`. Postgres is optional. The server never falls back from one to the other, so notes are never split across two places.
- **The MCP server uses only the Python standard library** (`mcp/mcp_stdio.py`), because plugins can't install Python packages. The official MCP SDK is used only in the tests.
- **Per-person Postgres logins are deferred** until after testing.

## What did not work
- A `git clone` with a placeholder URL left an empty `C:\team-context`, and `list` showed nothing. The tool now explains empty results.
- In psycopg 3, `with conn:` closes the connection. Use `conn.transaction()` instead.
- `/plugin marketplace update` didn't refresh the marketplace copy. `claude plugin marketplace update team-context` followed by `claude plugin update team-context@team-context` did.
- Users only get a change if `version` in `plugin.json` is bumped.

## Important files, commands and facts
- **Install:** `/plugin install team-context --marketplace dev-patel-ness/team-context`. The skills are `/team-context:share-session` and `/team-context:import-context`.
- **Tests:** `mcp\.venv\Scripts\python mcp\test_two_users.py` runs 64 checks against git and Postgres. `claude plugin validate .` checks the manifests.
- **Safety:**
  - secrets and emails are removed, and invisible Unicode is stripped;
  - `@` imports are disabled, and each note is wrapped in BEGIN/END NOTE markers;
  - symlinks and junctions are never followed, and tokens in URLs are masked;
  - the server only lets you edit your own notes, and git history shows any direct edits.
- **Auto-update:** set `"autoUpdate": true` on the marketplace entry in `~/.claude/settings.json`. Teammates turn it on in `/plugin` → **Marketplaces**.

## Open questions / next steps
- Run the two-person test with a teammate (step 3).
- Later: per-person Postgres logins, a hosted database, and possibly meaning-based search (pgvector).
- Choose a license if the plugin ever goes public.
