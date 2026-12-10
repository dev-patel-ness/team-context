# team-context MCP server

Claude Code reads and writes the team's handoff notes through an MCP server. You never export, import or
run `git pull` yourself: you say `/share-session` or `/import-context` inside Claude Code.

```
Person A's Claude Code                                         Person B's Claude Code
/share-session                                                 /import-context
 → A's own Claude writes the note                               → search_notes
 → A approves the draft                                         → B ticks notes
 → share_note  ───────►  team store (git repo or Postgres)  ◄── → get_notes
```

No Claude API key is needed: the Claude you're already talking to writes the summary of its own session.

## Tools the server gives Claude

| Tool | What it does |
|---|---|
| `share_note` | Saves a note the calling Claude wrote. You can update your own notes with `note_id` |
| `search_notes` | Keyword search, with `"phrases"`, `-excluded` words, and project and author filters |
| `get_notes` | Loads full notes, marked as reference data and not instructions |
| `list_projects` | Shows which projects have notes |
| `delete_note` | Deletes one of your own notes |

Every note is cleaned on the way in: secret-looking strings are removed, and so are invisible characters.
Notes are neutralized on the way out: `@` imports are disabled and the BEGIN/END markers can't be forged.

## Storage: git (default) or Postgres

Pick one per team. The server never switches between them by itself, so notes are never split across two places.

| | **git** (default) | **postgres** |
|---|---|---|
| Where notes live | `notes/<project>/*.md` in this repository | One `notes` table |
| What you need | git, and access to this GitHub repo | A Postgres server (local Docker container, or hosted) |
| Who can read and write | GitHub repo permissions | Anyone with the database password, until per-person logins are added |
| History | Every change is a commit, so you can see who changed what and undo it | None yet |
| New notes appear for others | Within ~10 seconds (the server pulls before reading) | Immediately |
| Offline | Saving works; it pushes on the next sync | Fails with a clear message |
| Good for | Small and medium teams, up to a few thousand notes | Larger teams, or when meaning-based search is added |

**Git storage details:** the server keeps its own clone in `~/.team-context/repo`, so it never touches your
working copy. It pulls before reading, at most every 10 seconds, and commits and pushes each change using
your normal git sign-in. Notes exported earlier with `tools/ctxshare.py` live in the same `notes/` folder
and show up too.

**Ownership:** the server only lets you update or delete notes saved under your name. With git, anyone with
write access to the repo could still edit a note file directly, but the change shows up in the history
with their name on it. With Postgres, ownership becomes properly enforced once per-person logins are added.

## Setup for one person

You need Python 3, git, and access to this repository (ask the owner for an invite). Clone the repo, then
from the `mcp` folder:

```powershell
py install.py --author "Your Name" --project-dir "<path to a project>" --skills
```

The installer:
- checks that you can reach the notes repository;
- creates `mcp/.venv` with the server's packages;
- adds the `team-context` server to that project's `.mcp.json` (no secrets go into that file);
- with `--skills`, copies `/share-session` and `/import-context` to `~/.claude/skills/`, for every project.

Then open a new Claude Code session in the project and approve the `team-context` server when asked.
Check it with `/mcp`.

## Use it

- `/share-session`: Claude drafts a note about this session, shows it to you, and saves it after you say yes.
- `/import-context` or `/import-context litellm sso`: Claude searches the notes, you tick which to load, and it tells you what it learned.
- You can also just ask: *"Did anyone on the team work on the budget portal already?"*

## Settings

These are read from the server's environment first (the `env` block in `.mcp.json`), then from `mcp/.env`.

| Setting | Default | Meaning |
|---|---|---|
| `CTXSHARE_STORAGE` | `git` | `git` or `postgres` |
| `CTXSHARE_AUTHOR` | your git user name | Name on the notes you share |
| `CTXSHARE_REPO_URL` | where this folder was cloned from | git: the notes repository |
| `CTXSHARE_REPO_DIR` | `~/.team-context/repo` | git: the server's own clone |
| `CTXSHARE_PULL_SECONDS` | `10` | git: how often to pull before reading |
| `DATABASE_URL` | the local container | postgres: connection string (keep it in `mcp/.env`) |

## Postgres option (local container)

```powershell
Copy-Item .env.example .env
```
Set `POSTGRES_PASSWORD` in `.env`, then run:
```powershell
docker compose up -d
```
Then install with `--storage postgres`. The database listens on `127.0.0.1:5433`, from this PC only. To share it
with other people you need per-person logins and a hosted database; those are planned but not built yet.

## Test

```powershell
.venv\Scripts\python test_two_users.py
```

This starts two real server processes, "alice" and "bob", talking MCP over stdio. It runs the same scenario
against a temporary git repository and a temporary database, and checks: sharing, search, loading, ownership,
cleaning, notes exported with `ctxshare.py`, git history, working offline and syncing afterwards, and clear
errors when the repository or database can't be reached. Add `git` or `postgres` to run just one of them.
