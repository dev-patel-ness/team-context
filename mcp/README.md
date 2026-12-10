# team-context MCP server

The next step after the git-notes tool: notes live in one Postgres database, and Claude Code reads and
writes them through an MCP server. There's no export or import step and no `git pull`: you say
`/share-session` or `/import-context` inside Claude Code.

```
Person A's Claude Code                     Postgres (Docker)                Person B's Claude Code
/share-session                                                              /import-context
 → A's own Claude writes the note                                            → search_notes
 → A approves the draft                                                      → B ticks notes
 → share_note  ───────────────►  notes table (keyword search)  ◄─────────── → get_notes
```

No Claude API key is needed: the Claude you're already talking to writes the summary of its own session.

## Tools the server gives Claude

| Tool | What it does |
|---|---|
| `share_note` | Saves a note the calling Claude wrote. You can update your own notes with `note_id` |
| `search_notes` | Keyword search (Postgres full-text) with project and author filters |
| `get_notes` | Loads full notes, marked as reference data and not instructions |
| `list_projects` | Shows which projects have notes |
| `delete_note` | Deletes one of your own notes |

Every note is cleaned on the way in: secret-looking strings are removed, and so are invisible characters.
Notes are neutralized on the way out: `@` imports are disabled and the BEGIN/END markers can't be forged.
You can only update or delete notes you wrote.

## 1. Start Postgres (one time, on the PC that hosts the database)

From the `mcp` folder, with Rancher Desktop running:

```powershell
Copy-Item .env.example .env
```
Open `.env` and replace `change-me` with a long random password. Then:
```powershell
docker compose up -d
```

The container is `team-context-postgres`. It's on port 5433, reachable from this PC only, and its data
lives in the `team-context_pgdata` volume. `docker compose down` stops it and keeps the data;
`docker compose down -v` deletes all notes.

## 2. Set up a person

```powershell
py install.py --author "Your Name" --project-dir "<path to a project>" --skills
```

This does three things:
- creates `mcp/.venv` with the `mcp` and `psycopg` packages;
- adds the `team-context` server to that project's `.mcp.json`;
- with `--skills`, copies `/share-session` and `/import-context` to `~/.claude/skills/`.

Then open a new Claude Code session in the project, and approve the `team-context` server when asked.

## 3. Use it

- `/share-session`: Claude drafts a note about this session, shows it to you, and saves it after you say yes.
- `/import-context` or `/import-context litellm sso`: Claude searches the notes, you tick which to load, and it tells you what it learned.
- You can also just ask: *"Did anyone on the team work on the budget portal already?"*

## Test

```powershell
.venv\Scripts\python test_two_users.py
```

This starts two real server processes, "alice" and "bob", talking MCP over stdio against a throwaway
database. It checks sharing, search, loading, ownership rules, cleaning, and the "database is down" message.

## Limits of this local setup

- **One PC.** Postgres only listens on `127.0.0.1`. To let teammates on the network use it, change the port line
  in `docker-compose.yml` to `"5433:5432"`, open port 5433 in the Windows firewall, and give each person
  `--database-url postgresql://team_context:<password>@<your-PC>:5433/team_context`. For real use, move to a managed
  database such as RDS.
- **Names are trusted.** Everyone connects with the same database user, so `CTXSHARE_AUTHOR` is taken on trust.
  Before real use, give each person their own database login, or run the server centrally over HTTP with SSO.
- **Keyword search only.** Searching by meaning (pgvector) needs an embedding model; it can be added later
  without changing the tools.
