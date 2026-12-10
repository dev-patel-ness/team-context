# team-context

Shared Claude Code context for the team. Everyone exports short summaries of their useful
Claude Code sessions here, and anyone can import them into their own sessions, so nobody
pays again to rebuild the same context.

- `tools/ctxshare.py`: the tool (one Python file, no required packages)
- `notes/<project>/<date>_<author>_<session>.md`: the shared session summaries

Full tool docs: [tools/README.md](tools/README.md)

**New: the team-context MCP server.** Instead of exporting files and running `git pull`, Claude Code
reads and writes notes directly through `/share-session` and `/import-context`, stored in this repo (default) or in Postgres.
See [mcp/README.md](mcp/README.md).

## One-time setup

Clone this repo, then tell ctxshare where the notes folder is and what name to put on your notes:

```powershell
git clone https://github.com/dev-patel-ness/team-context.git
```
```powershell
py team-context\tools\ctxshare.py config --store "<full path to>\team-context\notes" --author "Your Name"
```

Optional, for better summaries written by Claude Haiku instead of the offline summary:

```powershell
py -m pip install -r team-context\tools\requirements.txt
```
```powershell
ant auth login   # or set ANTHROPIC_API_KEY
```

## Share your sessions

```powershell
py tools\ctxshare.py export --days 7 --dry-run
```
Read the preview to make sure nothing sensitive is in it, then:
```powershell
py tools\ctxshare.py export --days 7
```
```powershell
git add notes ; git commit -m "Notes from <your name>" ; git push
```

## Use your teammates' sessions

```powershell
git pull
```
Then, from inside the project folder you're working in:
```powershell
py "<path to>\team-context\tools\ctxshare.py" import --link-claude-md
```
Tick the notes you want. Start Claude Code in that project folder and it loads them automatically.

## Rules

- This repo is private: keep it that way.
- Only summaries go here, never raw transcripts.
- Run `--dry-run` before your first export, and whenever a session touched secrets or customer data.
- Only give write access to people you trust: imported notes go into Claude's context. ctxshare marks
  them as reference data, turns `@` into `＠` so they can't pull in other files, and strips terminal
  control characters. That lowers the risk of a tampered note but doesn't remove it.
