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

## Use

| You type | What happens |
|---|---|
| `/team-context:share-session` | Claude drafts a note about this session, shows it to you, and saves it after you say yes |
| `/team-context:import-context` | Claude finds the team's notes for this project, you tick which to load, and it tells you what it learned |
| `/team-context:import-context litellm sso` | The same, searching for those words |
| *"Has anyone worked on the budget portal?"* | Claude searches the notes by itself |

Notes appear for teammates within about 10 seconds. If you're offline, sharing still works, and the note is
pushed the next time you're online.

## Updates

New versions arrive when the plugin's version number changes. To get them automatically, run `/plugin`,
open **Marketplaces**, choose `team-context` and turn on auto-update. Or update by hand:
```
/plugin marketplace update team-context
```

**For maintainers:** bump `version` in `.claude-plugin/plugin.json` with every change to the plugin, or users
won't get it. New notes don't need a version bump.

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
| `skills/` | `share-session` and `import-context` |
| `mcp/` | The MCP server (Python standard library only), tests, and the optional Postgres setup. See [mcp/README.md](mcp/README.md) |
| `notes/` | The team's notes, one markdown file each |
| `tools/ctxshare.py` | The older terminal tool that exports notes from session files. See [tools/README.md](tools/README.md) |
