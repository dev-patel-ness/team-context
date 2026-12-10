---
name: share-session
description: Share a handoff note about this Claude Code session with the team through the team-context MCP server. Use when the user asks to share, export or save this session or its context for teammates.
argument-hint: "[what to focus on]"
disable-model-invocation: true
---

Write a handoff note about this session so a teammate's Claude Code session can continue the work without redoing it. You write the note yourself from what happened in this conversation: no other summarizer is involved.

Extra focus from the user (may be empty): $ARGUMENTS

## 1. Draft the note

Use exactly these sections:

```
## Goal
## Outcome
(done / partly done / abandoned, in one or two lines)
## Key decisions
(bullets, each with the reason)
## What did not work
(bullets, so others can skip these dead ends)
## Important files, commands and facts
## Open questions / next steps
```

Rules:
- Be concrete: file names, functions, settings, versions, exact error messages, commands that worked.
- Stay under about 400 words. Leave out chit-chat and things the code itself makes obvious.
- Never include passwords, API keys, tokens, connection strings with passwords, customer data or personal data. Describe them instead ("the LiteLLM master key from .env").
- Paths relative to the project folder.

Also pick:
- **title**: one line, what the work was (e.g. "SSO login for the budget portal").
- **project**: the git repository or project folder name (run `git rev-parse --show-toplevel` if unsure, and use its last folder name).
- **branch**: the current git branch, or empty.
- **files**: up to 15 of the most important files, relative paths.
- **tags**: up to 5 short lowercase keywords.

## 2. Ask before sharing

Show the user the title, project, branch, files, tags and the full note. Ask whether to share it with the team as it is, or what to change. Notes are visible to everyone with access to the team database. Do not call any tool until the user agrees.

## 3. Share

After the user's OK, call `share_note` on the `team-context` MCP server with the title, summary (the note), project, branch, files and tags. If the user is updating a note they shared earlier in this session, pass its `note_id`.

Tell the user the note id it returned, in one line.
