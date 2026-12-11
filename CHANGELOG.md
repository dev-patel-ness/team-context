# Changelog

All notable changes to the team-context plugin. Installed copies update when the version changes
(see "Releasing" in the README).

## 0.4.0

- **New `/team-context:doctor`.** Checks Python, git, the plugin install, auto-update, access to the notes
  repository, and that the server starts and syncs. Each problem comes with the fix.
- **New `status` tool.** Shows the server version, who you are, where notes are kept, whether syncing works, and any
  changes still waiting to be sent.
- **Automatic checks on GitHub:**
  - every change runs the tests on Linux (git and Postgres) and on Windows (git);
  - it also validates the manifests, version numbers and changelog;
  - it fails if plugin code changed without a version bump;
  - every note is scanned for secrets.

## 0.3.1

- Security: the `git log` command shown when a note is loaded only contains plain, quoted file paths, so a
  note's file list can't add shell syntax.
- Security: a note's status and commit are kept only if valid, so a hand-edited note can't smuggle text
  outside the note markers.

## 0.3.0

- **Notes are written for the person who imports them:**
  - the sections are TL;DR, Current state, Decisions (with why), Dead ends, Gotchas, Next steps, and Verified vs assumed;
  - each note also records its status (done, in progress or abandoned) and the git commit it was written at.
- **The server checks drafts:**
  - `dry_run` checks a draft without saving it;
  - notes missing key sections, too thin, or pasted conversations are refused;
  - similar notes are detected, and you're offered an update instead of a duplicate.
- **Search** ranks recent and live work first, and flags automatic summaries as less reliable.
- **Loading a note** shows the commit it was written at, and how to see what has changed since.
- **Importing** checks the notes against the current code, and ends with a plan to start from.

## 0.2.1

- Security: a `notes/` folder that is a link is refused, and links left in older clones are replaced with plain
  files.

## 0.2.0

- **First release as a Claude Code plugin,** installed with
  `/plugin install team-context --marketplace dev-patel-ness/team-context`.
- **Nothing to install:** the server uses only the Python standard library.
- **Storage:** notes are kept in this git repository by default; Postgres is optional.
- Security: symlinks in the notes repository are never followed, and tokens in repository URLs are masked.
