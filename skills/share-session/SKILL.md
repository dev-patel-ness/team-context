---
name: share-session
description: Share a handoff note about this Claude Code session with the team through the team-context MCP server. Use when the user asks to share, export or save this session or its context for teammates.
argument-hint: "[what to focus on]"
disable-model-invocation: true
---

Write a handoff note about this session that lets a teammate's Claude Code session continue the work without asking anyone and without redoing it. You write the note yourself from this conversation and from the code. No other summarizer is involved.

Extra focus from the user (may be empty): $ARGUMENTS

## 1. Gather the facts

Run these in the project folder (skip any that fail, for example outside a git repository):
- `git rev-parse --show-toplevel`: the project is the last folder name of that path.
- `git rev-parse --abbrev-ref HEAD`: the branch.
- `git rev-parse HEAD`: the commit, so readers can see what changed after the note.
- `git status --short`: if there are uncommitted changes, say so under Current state.

Then look back over the session for what a newcomer would need: what was built or changed, what was decided and why, what failed, what is unfinished.

## 2. Draft the note

Write for a teammate who knows the codebase in general but was not in this session. Use exactly these headings:

```
## TL;DR
## Current state
## Decisions
## Dead ends
## Gotchas
## Next steps
## Verified vs assumed
```

What goes in each:
- **TL;DR**: 2-3 lines. What this work is, and where it stands. A reader who stops here should know whether the note matters to them.
- **Current state**: what works, what is broken or unfinished, and how to run or test it (the exact command). Mention uncommitted changes.
- **Decisions**: one bullet each: the decision, *why*, and the alternative that was rejected. "Used X because Y; rejected Z because W."
- **Dead ends**: what was tried and failed, with the exact error message or the reason, so nobody tries it again.
- **Gotchas**: versions, settings, environment quirks, ordering issues, anything surprising.
- **Next steps**: concrete actions naming files, functions or commands, in order. If the work is finished, write "None: the work is finished."
- **Verified vs assumed**: what was actually run or tested, and what is believed but not checked. Be honest: this is what tells the reader how far to trust the note.

Rules:
- Be concrete: real file paths, function names, commands, versions and error text. Leave out chit-chat and anything the code makes obvious.
- 200-500 words. Bullets over paragraphs.
- Never include passwords, API keys, tokens, connection strings with passwords, customer data or personal data. Describe them instead ("the LiteLLM master key from .env").
- Paths relative to the project folder.

Also pick:
- **title**: one line saying what the work is (e.g. "SSO login for the budget portal: Entra ID app registration").
- **status**: `done`, `in-progress` or `abandoned`.
- **files**: the 3-10 files a reader should open first.
- **tags**: up to 5 short lowercase keywords.

## 3. Check it with the server

Call `share_note` on the `team-context` MCP server with everything above (title, summary, status, project, branch, commit, files, tags) and `dry_run: true`. Nothing is saved yet.
- If it lists problems, fix the note and check again.
- If it lists one of **your own** similar notes, plan to ask the user whether to update that note (pass its `note_id`) or keep a separate one (`new_note: true`). Updating is usually better: readers then find one current note, not several old ones.
- If it lists **teammates'** similar notes, mention them to the user:
  - **If your note makes one of them out of date** (the same work, now further along or done differently), suggest replacing it: pass its id in `supersedes`. The old note is then hidden from search and points to yours. Only do this if the user agrees.
  - **Otherwise** say in your note how it relates (builds on, differs from).
- Consider its suggestions, and apply the ones that make sense.

## 4. Ask before sharing

Show the user the title, status, project, branch, commit, files, tags and the full note, plus any similar notes and your recommendation. Ask whether to share it as it is, or what to change. Everyone with access to the team's notes will see it. Do not save until the user agrees.

## 5. Share

After the user's OK, call `share_note` again without `dry_run`, adding what the user chose: `note_id`, `new_note: true`, or `supersedes`. Tell the user the note id in one line.
