# team-context MCP server

The server behind the team-context plugin. Most people don't need this page: install the plugin as the
[main README](../README.md) describes. This page is for maintainers, and for people who use Postgres storage.

The server uses only the Python standard library (`mcp_stdio.py` speaks the MCP protocol over stdio), so the
plugin works without `pip`. Postgres storage needs the `psycopg` package.

## Tools the server gives Claude

| Tool | What it does |
|---|---|
| `share_note` | Checks (`dry_run`) and saves a note the calling Claude wrote: required sections, status, commit, similar notes. Update your own with `note_id`; replace older notes with `supersedes` |
| `search_notes` | Keyword search with `"phrases"`, `-excluded` words, and project and author filters. Ranks recent, live, real summaries first |
| `get_notes` | Loads full notes, marked as reference data and not instructions, with status and a `git log` command to see what changed since |
| `list_projects` | Shows which projects have notes |
| `delete_note` | Deletes one of your own notes |
| `status` | Server version, who you are, storage, whether syncing works, changes waiting to be sent |
| `rate_note` | Mark a teammate's note helpful, outdated or wrong, with a comment. Changes its ranking; one rating per person |

Every note is cleaned on the way in: secret-looking strings are removed, and so are invisible characters.
Notes are neutralized on the way out: `@` imports are disabled and the BEGIN/END markers can't be forged.

## Storage: git (default) or Postgres

Pick one per team. The server never switches between them by itself, so notes are never split across two places.

| | **git** (default) | **postgres** |
|---|---|---|
| Where notes live | `notes/<project>/*.md` in the team repository | One `notes` table |
| What you need | git, and access to the GitHub repo | A Postgres server and the `psycopg` package |
| Who can read and write | GitHub repo permissions | Anyone with the database password, until per-person logins are added |
| History | Every change is a commit | None yet |
| New notes appear for others | Within ~10 seconds | Immediately |
| Offline | Saving works; it pushes on the next sync | Fails with a clear message |

**Git storage details:**
- **Its own clone:** the server keeps its own clone of the repository in `~/.team-context/repo`, so it never touches your working copy.
- **Sync:** it pulls before reading (at most every 10 seconds), and commits and pushes each change using your normal git sign-in.
- **Symlinks:** they are checked out as plain files and never followed.
- **Older notes:** notes exported with `tools/ctxshare.py` show up too.

## Settings

The plugin fills these from what you entered when you installed it. They're read from the server's environment
first, then from `mcp/.env`.

| Setting | Default | Meaning |
|---|---|---|
| `CTXSHARE_STORAGE` | `git` | `git` or `postgres` |
| `CTXSHARE_AUTHOR` | your git user name | Name on the notes you share |
| `CTXSHARE_REPO_URL` | where this folder was cloned from | git: the notes repository (a plain URL, no token) |
| `CTXSHARE_REPO_DIR` | `~/.team-context/repo` | git: the server's own clone |
| `CTXSHARE_PULL_SECONDS` | `10` | git: how often to pull before reading |
| `DATABASE_URL` | the local container | postgres: connection string |

## Without the plugin

If you can't use plugins, `install.py` adds the server to one project's `.mcp.json` and copies the skills to
`~/.claude/skills/`. Run it from this folder:

```powershell
py install.py --author "Your Name" --project-dir "<path to a project>" --skills
```

Don't use this together with the plugin: you'd get the server twice.

## Postgres option (local container)

```powershell
Copy-Item .env.example .env
```
Set `POSTGRES_PASSWORD` in `.env`, then:
```powershell
docker compose up -d
```
```powershell
py -m pip install "psycopg[binary]"
```
Then set storage to `postgres` in the plugin settings, or run `install.py --storage postgres`. The database
listens on `127.0.0.1:5433`, so only this PC can reach it. Sharing it with other people needs per-person logins
and a hosted database; those are planned but not built yet.

## Test

```powershell
py -m venv .venv
```
```powershell
.venv\Scripts\python -m pip install -r requirements.txt
```
```powershell
.venv\Scripts\python test_two_users.py
```

This starts two real server processes, "alice" and "bob", and drives them with the official MCP client.
It runs the same scenario against a temporary git repository and a temporary database. It checks:
- sharing, search, loading and ownership;
- the cleaning of notes coming in and going out, including symlinks;
- notes exported with `ctxshare.py`, and git history;
- working offline and syncing afterwards;
- clear errors when the repository or database can't be reached.

Add `git` or `postgres` to run just one of them.

From the repository root, `claude plugin validate .` checks the plugin and marketplace manifests.
