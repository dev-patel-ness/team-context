# team-context

Share what you learned in a Claude Code session with your team, and start your own sessions from what
they learned. Claude writes a short handoff note about the session (goal, decisions, dead ends, files,
next steps). You approve it, and teammates' Claude sessions can find and load it.

No API key is needed: the Claude you're already talking to writes the note. Notes are kept in this
repository (`notes/`), so GitHub decides who can read and write them.

## Install (once per person)

You need:
- **Python 3**: on Windows, `py --version` should work.
- **git**, signed in to GitHub, with access to this private repository. Accept the invite, then check that
  `git clone https://github.com/dev-patel-ness/team-context.git` works for you.

In Claude Code (the desktop app's Code tab, or `claude` in a terminal), run:

```
/plugin install team-context --marketplace dev-patel-ness/team-context
```

On Claude Code versions before 2.1.275, use these two commands instead:
```
/plugin marketplace add dev-patel-ness/team-context
/plugin install team-context@team-context
```

The installer asks for a few settings. You can usually keep the defaults:

| Setting | Default | When to change it |
|---|---|---|
| Your name | your git user name | If you want a different name on your notes |
| Python command | `py` | On macOS or Linux, use `python3` |
| Storage | `git` | Only if your team uses Postgres |
| Notes repository | this repo | Only if your team keeps notes elsewhere |
| Database URL | (empty) | Only for Postgres storage |

Then run `/reload-plugins`, or start a new session. Run `/mcp` to check: `plugin:team-context:team-context`
should show as connected. To change settings later, run `/plugin configure team-context@team-context`.

**Something not working?** Run `/team-context:doctor`. It checks:
- Python and git;
- the plugin install and auto-update;
- access to the notes repository;
- that the server starts and syncs.

It explains how to fix anything it finds.

## Use

| You type | What happens |
|---|---|
| `/team-context:share-session` | Claude drafts a handoff note about this session, has the server check it, shows it to you, and saves it after you say yes |
| `/team-context:import-context` | Claude finds the team's notes for this project, you tick which to load, it checks them against the current code, and it gives you a plan to start from |
| `/team-context:import-context litellm sso` | The same, searching for those words |
| `/team-context:evaluate-note 9bb661fc` | Claude tests whether that note alone lets a newcomer continue, scores it out of 6, and says what's missing |
| `/team-context:doctor` | Claude checks your setup and explains how to fix any problem |
| *"Has anyone worked on the budget portal?"* | Claude searches the notes by itself |

Notes appear for teammates within about 10 seconds. If you're offline, sharing still works, and the note is
pushed the next time you're online.

## What a note contains

Every note is written for a teammate who wasn't in the session:

| Section | What it says |
|---|---|
| **TL;DR** | What this is and where it stands, in 2-3 lines |
| **Current state** | What works, what's broken, and how to run or test it |
| **Decisions** | Each one with why, and the alternative that was rejected |
| **Dead ends** | What failed and why, so nobody repeats it |
| **Gotchas** | Versions, settings, quirks, exact error messages |
| **Next steps** | Concrete actions naming files and functions |
| **Verified vs assumed** | What was actually tested, and what wasn't |

Each note also records:
- its **status**: done, in progress or abandoned;
- the **git commit** it was written at, so whoever imports it can see what changed since.

The server refuses notes that are missing key sections, too thin, or a pasted conversation. If you already
have a note on the same topic, it offers to update that note instead, so readers find one current note.
Search ranks recent and still-relevant work first. It also flags older automatic notes, which list prompts
rather than decisions, as less reliable.

## Keeping notes useful over time

- **Rate what you read.** After importing, Claude asks whether a note was `helpful`, `outdated` or `wrong`, and
  you can add a one-line comment. Helpful notes rank higher for the next person; outdated and wrong ones sink.
  The author sees the comments when the note is loaded.
- **Replace, don't pile up.** When you share a note that makes a teammate's older note out of date, Claude
  suggests replacing it. The old note is then hidden from search and points to yours.
- **Check a note's quality** with `/team-context:evaluate-note <id>`. It tells you whether the note alone is
  enough for someone new, and what to add.
- **See the big picture** with `py scripts/notes_report.py ~/.team-context/repo`. It lists:
  - notes readers call outdated or wrong;
  - notes missing key sections;
  - automatic summaries;
  - stale and stalled work;
  - the most helpful notes.

## Updates

New versions arrive when the plugin's version number changes. To get them automatically, run `/plugin`,
open **Marketplaces**, choose `team-context` and turn on auto-update. Or update by hand:
```
/plugin marketplace update team-context
```

## Releasing (maintainers)

Installed copies only update when the version number changes, so every change to the plugin's code needs a release:

1. Bump the version in two places, `.claude-plugin/plugin.json` and `VERSION` in `mcp/server.py`:
   - patch (`0.4.1`) for fixes;
   - minor (`0.5.0`) for new features.
2. Add a `## <version>` entry to `CHANGELOG.md`, saying what changed for users.
3. Run the checks:
   ```powershell
   py scripts/check_release.py --base origin/main
   ```
   ```powershell
   mcp\.venv\Scripts\python mcp\test_two_users.py
   ```
4. Commit and push. GitHub Actions runs the same checks on every push and pull request:
   - the tests on Linux (git and Postgres) and on Windows;
   - the release check, which fails if plugin code changed without a version bump.

New notes don't need a release. Every push that touches `notes/` is scanned for secrets instead.

## Safety

- Only notes are shared, never raw session transcripts. Claude shows you each note before saving it.
- Secret-looking strings (API keys, tokens, passwords, connection strings) and email addresses are removed
  before a note is saved.
- Notes loaded into a session are marked as reference data, not instructions. `@` file imports, fake note
  markers, invisible characters and symlinks are all neutralized.
- You can only update or delete your own notes through Claude. Anyone with write access to this repo could
  still edit a note file directly, but git history shows who did.
- Keep this repository private, and only give access to people you trust.

## What's in this repository

| Path | What it is |
|---|---|
| `.claude-plugin/` | Plugin and marketplace manifests |
| `skills/` | `share-session`, `import-context`, `evaluate-note` and `doctor` |
| `mcp/` | The MCP server (Python standard library only), tests, and the optional Postgres setup. See [mcp/README.md](mcp/README.md) |
| `notes/` | The team's notes, one markdown file each |
| `scripts/` | Release check and notes secret scan (run by CI), and the notes health report |
| `.github/workflows/` | CI: tests, release check, notes scan |
| `CHANGELOG.md` | What changed in each version |
| `tools/ctxshare.py` | The older terminal tool that exports notes from session files. See [tools/README.md](tools/README.md) |
