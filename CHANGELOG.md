# Changelog

All notable changes to the team-context plugin. Installed copies update when the version changes
(see "Releasing" in the README).

## 0.5.0

- **Feedback:** the new `rate_note` tool lets readers mark a teammate's note `helpful`, `outdated` or `wrong`, with
  a short comment.
  - Helpful notes rank higher in search; outdated and wrong ones sink.
  - Search results show the votes, and a loaded note shows the latest comments inside its markers.
  - One rating per person per note; rating again replaces yours. Nobody can rate their own note.
- **Replacing notes:** `share_note` takes `supersedes`, the ids of older notes the new one replaces, anyone's.
  - Replaced notes are hidden from search; `include_replaced` shows them.
  - A replaced note points to its replacement, and the replacement lists what it replaces.
- **New `/team-context:evaluate-note <id>`:**
  - it checks whether a note, on its own, answers the six questions a newcomer has, and scores it out of 6;
  - it checks key claims against the code, and suggests the changes that would help most;
  - it offers to improve your own note, or to rate a teammate's.
- **`/team-context:import-context`** shows readers' feedback, offers the newer note when one was replaced, and asks
  whether to rate the notes you used.
- **`/team-context:share-session`** suggests replacing a teammate's similar note when yours makes it out of date.
- **New `scripts/notes_report.py`:** a health report on the team's notes. It covers:
  - notes readers call outdated or wrong;
  - notes missing key sections;
  - automatic summaries;
  - stale and stalled work;
  - the most helpful notes;
  - a table per project.
- **Feedback storage:**
  - git: feedback is stored in `notes/.feedback/<note>/<person>.json`, one file per person, and the secret scan
    covers it;
  - Postgres: a `feedback` table and a `supersedes` column, both added in place.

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
