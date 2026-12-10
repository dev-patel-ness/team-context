# ctxshare: share Claude Code context with your team

Pick your Claude Code sessions with checkboxes and share short summaries of them. Teammates pick
which summaries to load into their own sessions, so nobody pays again to rebuild the same context.

```
Person A                                   Person B
--------                                   --------
ctxshare export                            ctxshare import
  [x] Fix auth token refresh                 [x] A: Fix auth token refresh   <- same project, pre-ticked
  [ ] Random debugging                       [ ] C: Upgrade vLLM
  -> summarize (Claude Haiku or offline)     -> writes .claude/imported-context.md
  -> strip secrets                           -> CLAUDE.md loads it in every new session
  -> save to shared folder  ---- git / OneDrive / network drive ---->
```

A 6 MB session becomes a note of about 2k tokens. Only notes are shared, never raw transcripts.

## Setup (once per person)

Needs Python 3.9+. There are no required packages. For better summaries, add the Anthropic SDK and sign in:

```powershell
py -m pip install -r requirements.txt
```
```powershell
ant auth login   # or set ANTHROPIC_API_KEY
```

Without either, ctxshare still works and builds an offline summary from the prompts, the files touched and Claude's last reply.

Point everyone at the same shared folder (a git repo, a OneDrive folder or a network drive):

```powershell
py ctxshare.py config --store "C:\path\to\team-context" --author "Your Name"
```

## Use

Share your sessions:
```powershell
py ctxshare.py export
```
Load teammates' sessions into the project you're in:
```powershell
py ctxshare.py import --link-claude-md
```
See what's shared:
```powershell
py ctxshare.py list --search "auth router"
```

Picker keys: up/down to move, space to tick, `a` to tick all or none, enter to confirm, `q` to cancel.
In a terminal without arrow-key support it falls back to typing numbers (`1,3-5`, `all`).

Useful options:

| Option | Command | What it does |
|---|---|---|
| `--days 7` | export | only sessions from the last 7 days (default 30) |
| `--project smart-router` | all | filter by project |
| `--search "words"` / `--author name` | import, list | filter team notes |
| `--select 1,3` / `all` / `suggested` | export, import | skip the picker (scripts, hooks) |
| `--offline` | export | never call the Claude API |
| `--dry-run` | export | print the notes instead of saving them |
| `--stdout` | import | print instead of writing the file |

## What gets shared

Each note is a markdown file: `<store>/<project>/<date>_<author>_<session>.md`, with a header
(title, author, project, branch, dates, files touched) and these sections: Goal, Outcome, Key decisions,
What did not work, Important files, and Next steps.

Before anything is saved, and before anything is sent to the Claude API, ctxshare removes:
API keys (Anthropic, OpenAI-style, AWS, GitHub, Slack), JWTs, bearer tokens, `password=` / `token:` values,
database URLs with passwords, private keys, email addresses, and your home folder path.
**This is pattern matching, not a guarantee.** Read your notes (`--dry-run`) before sharing anything sensitive.

## How it reads sessions

Claude Code saves each session as a JSONL file under `~/.claude/projects/<folder>/<session-id>.jsonl`.
ctxshare keeps what people typed and Claude's replies, plus tool names and file paths. It skips tool
output, subagent traffic, system reminders and app events. Very long sessions are trimmed in the middle
(the start and end are kept) before summarizing. That file format is internal to Claude Code and may change.

## Limits of this prototype

- Search is plain keyword matching. Once there are hundreds of notes, move them to Postgres + pgvector and search by meaning.
- Import writes one file and replaces it each time. There is no merge of earlier imports.
- No access control beyond who can open the shared folder.
- Notes can go stale. Each one records its date and branch, and the import header tells Claude to check the code first.

## Files

- `ctxshare.py`: the whole tool, a single file
- `test_ctxshare.py`: quick checks (`py test_ctxshare.py`)
- `requirements.txt`: optional `anthropic` SDK
