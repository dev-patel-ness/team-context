"""Where team-context notes are kept: a git repository (default) or Postgres.

Both stores offer the same five operations, so the MCP tools don't care which one is used:
  share(note, note_id, author) -> (id, created, synced)
  search(query, project, author, limit) -> [note summaries]
  get(ids) -> [full notes]
  projects() -> [project stats]
  delete(note_id, author) -> deleted title, or None

Note ids are strings: 8 hex characters in git, numbers in Postgres.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import secrets
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path

import ctxshare
import quality


class StoreError(Exception):
    """A problem the user can act on; the message is shown to them."""


RATINGS = ("helpful", "outdated", "wrong")
NOTE_ID = re.compile(r"[0-9a-f]{8}|\d{1,12}")  # git notes: 8 hex characters; Postgres notes: numbers


def now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def parse_time(value) -> dt.datetime | None:
    if isinstance(value, dt.datetime):
        return value
    if not value:
        return None
    try:
        t = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


# =========================================================================== git

class GitStore:
    """Notes are markdown files in notes/<project>/ of a git repository that the whole team can push to.

    The server keeps its own clone (not your working copy), pulls before reading, and commits and
    pushes each change. If GitHub can't be reached, changes are committed locally and pushed on the
    next successful sync.
    """

    kind = "git"

    def __init__(self, repo_dir: Path, url: str | None, pull_every: float = 10.0):
        self.dir = Path(repo_dir)
        self.url = url
        self.pull_every = pull_every
        self._last_pull = 0.0
        self._symlinks_off = False
        self.warning = ""  # last sync problem, shown to the user with the next answer

    # ------------------------------------------------------------- git plumbing

    def _run(self, args: list[str], timeout: int = 90) -> subprocess.CompletedProcess:
        env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}  # fail instead of waiting for a password prompt
        try:
            return subprocess.run(["git", *args], capture_output=True, text=True, timeout=timeout,
                                  env=env, stdin=subprocess.DEVNULL)  # stdin is the MCP channel: never share it
        except FileNotFoundError:
            raise StoreError("git is not installed or not on PATH.") from None
        except subprocess.TimeoutExpired:
            raise StoreError(f"git {args[0] if args[0] != '-C' else args[2]} took too long (network problem?).") from None

    def _git(self, *args: str, check: bool = True, timeout: int = 90) -> subprocess.CompletedProcess:
        r = self._run(["-C", str(self.dir), *args], timeout=timeout)
        if check and r.returncode:
            raise StoreError(f"git {args[0]} failed: {_last_line(r.stderr)}")
        return r

    def _ensure_repo(self):
        if (self.dir / ".git").exists():
            if not self._symlinks_off:
                # A teammate could commit a symlink that points at a file on the reader's PC: check them out
                # as plain text files instead, and replace any links an older clone already has on disk.
                self._git("config", "core.symlinks", "false", check=False)
                self._replace_links()
                self._symlinks_off = True
            return
        if not self.url:
            raise StoreError("No notes repository configured: set CTXSHARE_REPO_URL to the team's git repository.")
        self.dir.parent.mkdir(parents=True, exist_ok=True)
        r = self._run(["clone", "-q", "-c", "core.symlinks=false", self.url, str(self.dir)], timeout=180)
        if r.returncode:
            raise StoreError(f"Could not clone the notes repository {redact_url(self.url)}: "
                             f"{redact_url(_last_line(r.stderr))}. "
                             "Check that you have access to it and that git can sign in to GitHub.")
        self._symlinks_off = True

    def _replace_links(self):
        """Remove symlinks and junctions from the working tree, and let git write plain files in their place."""
        links = []
        for root, dirs, files in os.walk(self.dir):  # does not descend into linked folders
            if Path(root) == self.dir and ".git" in dirs:
                dirs.remove(".git")
            for name in dirs + files:
                if _is_link(Path(root) / name):
                    links.append(Path(root) / name)
            dirs[:] = [d for d in dirs if not _is_link(Path(root) / d)]
        for link in links:
            try:
                link.unlink()  # removes the link itself, never what it points to
            except OSError:
                os.rmdir(link)  # a directory link or junction on Windows
        if links:
            self._git("checkout", "--", *[str(p.relative_to(self.dir)) for p in links], check=False)

    def _notes_dir(self) -> Path:
        """notes/ itself must be a real folder inside the clone, not a link to somewhere else."""
        notes = self.dir / "notes"
        try:
            outside = notes.exists() and not notes.resolve().is_relative_to(self.dir.resolve())
        except OSError:
            outside = True
        if _is_link(notes) or outside:
            raise StoreError("The notes folder in the repository is a link to somewhere else, so it won't be used. "
                             "Ask the repository owner to check notes/.")
        return notes

    def _inside_notes(self, path: Path) -> bool:
        """Only real files and folders inside notes/: never follow a link out of the repository."""
        try:
            return (not _is_link(path)
                    and path.resolve().is_relative_to(self._notes_dir().resolve()))
        except OSError:
            return False

    @contextmanager
    def _lock(self):
        """Two Claude sessions on one PC share the clone: let one of them use git at a time."""
        path = self.dir / ".git" / "team-context.lock"
        deadline = time.time() + 60
        while True:
            try:
                os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                break
            except FileExistsError:
                try:
                    if time.time() - path.stat().st_mtime > 180:  # left behind by a crashed server
                        path.unlink(missing_ok=True)
                        continue
                except FileNotFoundError:
                    continue
                if time.time() > deadline:
                    raise StoreError("The notes repository is busy with another session. Try again in a moment.")
                time.sleep(0.2)
        try:
            yield
        finally:
            path.unlink(missing_ok=True)

    def _sync(self, force: bool = False):
        """Pull the team's latest notes, and push anything left over from an earlier failed push."""
        if not force and time.time() - self._last_pull < self.pull_every:
            return
        r = self._git("pull", "-q", "--rebase", "--autostash", check=False)
        if r.returncode:
            self._git("rebase", "--abort", check=False)
            self.warning = ("Could not get the latest notes from the team repository "
                            f"({_last_line(r.stderr)}). Showing the notes on this PC.")
            return
        self._last_pull = time.time()
        self.warning = ""
        if self._ahead():
            self._push()

    def _ahead(self) -> int:
        r = self._git("rev-list", "--count", "@{u}..HEAD", check=False)
        return int(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip().isdigit() else 0

    def _push(self) -> bool:
        for _ in range(3):
            if self._git("push", "-q", check=False).returncode == 0:
                return True
            if self._git("pull", "-q", "--rebase", check=False).returncode:  # someone pushed first: replay ours on top
                self._git("rebase", "--abort", check=False)
                break
        self.warning = ("Your change is saved on this PC but could not be pushed to the team repository yet "
                        "(offline, or no write access). It will be pushed on the next successful sync.")
        return False

    def _commit(self, message: str, author: str):
        identity = []
        if not self._git("config", "user.email", check=False).stdout.strip():
            identity = ["-c", f"user.name={author}", "-c", f"user.email={ctxshare.slug(author, 40)}@team-context.local"]
        self._git(*identity, "commit", "-q", "-m", message)

    # ------------------------------------------------------------- notes on disk

    def _notes(self) -> list[dict]:
        out = []
        for path in self._notes_dir().glob("*/*.md"):
            if not self._inside_notes(path) or not self._inside_notes(path.parent):
                continue
            m = ctxshare.read_summary(path)
            if m:
                out.append(_normalize(m, path))
        return out

    def _find(self, note_id: str) -> dict | None:
        note_id = str(note_id).strip().lstrip("#").lower()
        if not note_id:
            return None
        return next((n for n in self._notes() if n["id"] == note_id), None)

    # ------------------------------------------------------------- operations

    def share(self, note: dict, note_id: str, author: str):
        self._ensure_repo()
        with self._lock():
            self._sync(force=True)
            stamp = now()
            if note_id:
                old = self._find(note_id)
                if not old or old["author"] != author:
                    raise StoreError(f"Note #{note_id} does not exist or was written by someone else; "
                                     "you can only update your own notes.")
                path, nid, full_id, created = old["path"], old["id"], old["full_id"], old["created_at"] or stamp
            else:
                full_id = nid = secrets.token_hex(4)
                created = stamp
                path = (self.dir / "notes" / ctxshare.slug(note["project"] or "no-project")
                        / f"{created:%Y-%m-%d}_{ctxshare.slug(author, 20)}_{nid}.md")
            meta = {
                "id": full_id, "title": note["title"], "author": author, "project": note["project"],
                "branch": note["branch"], "created_at": created.isoformat(timespec="seconds"),
                "updated_at": stamp.isoformat(timespec="seconds"), "summarizer": "claude-session",
                "status": note.get("status", ""), "commit": note.get("commit", ""),
                "files": note["files"], "tags": note["tags"], "supersedes": note.get("supersedes", []),
            }
            if _is_link(path.parent) or not path.parent.parent.resolve().is_relative_to(self._notes_dir().resolve()):
                raise StoreError("Refusing to write outside the notes folder (a link in the repository?).")
            path.parent.mkdir(parents=True, exist_ok=True)
            if (path.exists() and not self._inside_notes(path)) or not self._inside_notes(path.parent):
                raise StoreError("Refusing to write outside the notes folder (a symlink in the repository?).")
            path.write_text(ctxshare.write_front_matter(meta) + f"# {note['title']}\n\n{note['summary']}\n",
                            encoding="utf-8")
            self._git("add", "--", str(path.relative_to(self.dir)))
            self._commit(f"{'Update' if note_id else 'Add'} note: {note['title']}"[:120], author)
            synced = self._push()
        return nid, not note_id, synced

    def search(self, query: str, project: str, author: str, limit: int) -> list[dict]:
        """Matching notes with a relevance score, enriched with feedback and replacements."""
        self._read_prep()
        everything = self._notes()
        notes = [n for n in everything
                 if (not project or n["project"].lower() == project.lower())
                 and (not author or author.lower() in n["author"].lower())]
        if not query.strip():
            notes.sort(key=_newest_first)
            rows = [{**n, "score": _weight(n), "snippet": n["summary"][:200]} for n in notes[:limit]]
            return self._enrich(rows, everything)
        include, exclude = _parse_query(query)
        scored = []
        for n in notes:
            fields = (n["title"].lower(), f"{n['project']} {' '.join(n['tags'])}".lower(),
                      f"{n['summary']} {' '.join(n['files'])}".lower())
            if any(_hits(t, " ".join(fields)) for t in exclude):
                continue
            score = 0
            for term in include:
                found = [_hits(term, f) for f in fields]
                if not any(found):
                    score = 0
                    break
                score += 3 * found[0] + 2 * found[1] + found[2]
            if score:
                scored.append((score * _weight(n), n))
        scored.sort(key=lambda sn: (-sn[0], _newest_first(sn[1])))
        rows = [{**n, "score": s, "snippet": _snippet(n["summary"], include)} for s, n in scored[:limit]]
        return self._enrich(rows, everything)

    def in_project(self, project: str) -> list[dict]:
        self._read_prep()
        return [n for n in self._notes() if n["project"].lower() == project.lower()]

    def get(self, ids: list[str]) -> list[dict]:
        self._read_prep()
        everything = self._notes()
        wanted = {str(i).strip().lstrip("#").lower() for i in ids}
        found = [n for n in everything if n["id"] in wanted]
        found.sort(key=_newest_first)
        return self._enrich(found, everything)

    # ------------------------------------------------------------- feedback and replacements

    def _feedback_dir(self) -> Path:
        return self._notes_dir() / ".feedback"

    def _feedback(self) -> dict[str, list[dict]]:
        """note id -> [{rater, rating, comment, at}], one entry per person (their latest)."""
        out: dict[str, list[dict]] = {}
        root = self._feedback_dir()
        if not root.is_dir() or _is_link(root):
            return out
        for path in root.glob("*/*.json"):
            if not self._inside_notes(path) or not self._inside_notes(path.parent):
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            rating = str(data.get("rating", "")).lower() if isinstance(data, dict) else ""
            if rating not in RATINGS:
                continue
            out.setdefault(path.parent.name.lower(), []).append({
                "rater": ctxshare.safe_line(str(data.get("rater") or path.stem))[:80],
                "rating": rating,
                "comment": ctxshare.safe_line(str(data.get("comment") or ""))[:500],
                "at": parse_time(data.get("at")),
            })
        return out

    def _enrich(self, rows: list[dict], everything: list[dict]) -> list[dict]:
        feedback = self._feedback()
        by_id = {n["id"]: n for n in everything}
        replaced_by: dict[str, dict] = {}
        for n in sorted(everything, key=_newest_first, reverse=True):  # the newest replacement wins
            for old in n.get("supersedes", []):
                if old != n["id"]:
                    replaced_by[old] = {"id": n["id"], "title": n["title"]}
        return [{**r, "feedback": feedback.get(r["id"], []), "replaced_by": replaced_by.get(r["id"]),
                 "supersedes": [{"id": s, "title": by_id[s]["title"]} for s in r.get("supersedes", []) if s in by_id]}
                for r in rows]

    def exists(self, ids: list[str]) -> dict[str, dict]:
        self._read_prep()
        wanted = {str(i).strip().lstrip("#").lower() for i in ids}
        return {n["id"]: n for n in self._notes() if n["id"] in wanted}

    def rate(self, note_id: str, rater: str, rating: str, comment: str) -> str:
        self._ensure_repo()
        with self._lock():
            self._sync(force=True)
            note = self._find(note_id)
            if not note:
                raise StoreError(f"Note #{note_id} does not exist.")
            if note["author"] == rater:
                raise StoreError("You can't rate your own note. Update it instead (share_note with note_id).")
            folder = self._feedback_dir() / note["id"]
            path = folder / f"{ctxshare.slug(rater, 40)}.json"
            if _is_link(folder) or (folder.exists() and not self._inside_notes(folder)):
                raise StoreError("Refusing to write outside the notes folder (a link in the repository?).")
            folder.mkdir(parents=True, exist_ok=True)
            if (path.exists() and not self._inside_notes(path)) or not self._inside_notes(folder):
                raise StoreError("Refusing to write outside the notes folder (a link in the repository?).")
            path.write_text(json.dumps({"note": note["id"], "rater": rater, "rating": rating, "comment": comment,
                                        "at": now().isoformat(timespec="seconds")}, indent=2) + "\n",
                            encoding="utf-8")
            self._git("add", "--", str(path.relative_to(self.dir)))
            self._commit(f"Rate note: {note['title']}: {rating}"[:120], rater)
            self._push()
        return note["title"]

    def projects(self) -> list[dict]:
        self._read_prep()
        stats: dict[str, dict] = {}
        for n in self._notes():
            s = stats.setdefault(n["project"], {"project": n["project"], "n": 0, "people": set(), "latest": None})
            s["n"] += 1
            s["people"].add(n["author"])
            if n["created_at"] and (not s["latest"] or n["created_at"] > s["latest"]):
                s["latest"] = n["created_at"]
        rows = [{**s, "people": len(s["people"])} for s in stats.values()]
        rows.sort(key=lambda r: r["latest"] or dt.datetime.min.replace(tzinfo=dt.timezone.utc), reverse=True)
        return rows

    def delete(self, note_id: str, author: str) -> str | None:
        self._ensure_repo()
        with self._lock():
            self._sync(force=True)
            old = self._find(note_id)
            if not old or old["author"] != author:
                return None
            self._git("rm", "-q", "--", str(old["path"].relative_to(self.dir)))
            feedback = self._feedback_dir() / old["id"]
            if feedback.is_dir() and not _is_link(feedback):
                self._git("rm", "-q", "-r", "--ignore-unmatch", "--", str(feedback.relative_to(self.dir)))
            self._commit(f"Delete note: {old['title']}"[:120], author)
            self._push()
        return old["title"]

    def _read_prep(self):
        self._ensure_repo()
        with self._lock():
            self._sync()

    def status(self) -> dict:
        """Health of the git store, for the status tool and the doctor."""
        info = {"storage": "git", "repository": redact_url(self.url or "(not set)"), "clone": str(self.dir)}
        self._ensure_repo()
        with self._lock():
            self._sync(force=True)
            info["synced"] = not self.warning
            info["unpushed_changes"] = self._ahead()
            notes = self._notes()
        info["notes"] = len(notes)
        info["projects"] = len({n["project"] for n in notes})
        return info


def _normalize(m: dict, path: Path) -> dict:
    """One shape for notes from this server and notes exported earlier with ctxshare.py."""
    full_id = str(m.get("id") or path.stem.rsplit("_", 1)[-1])
    body = re.sub(r"^# .*\n+", "", m.get("body", ""), count=1).strip()
    created = (parse_time(m.get("created_at")) or parse_time(m.get("exported_at"))
               or parse_time(m.get("session_end")))
    return {
        "id": full_id[:8].lower(), "full_id": full_id, "title": str(m.get("title") or path.stem),
        "author": str(m.get("author") or "?"), "project": str(m.get("project") or ""),
        "branch": str(m.get("branch") or ""), "summary": body,
        "files": [str(f) for f in (m.get("files") or []) if isinstance(f, str)],
        "tags": [str(t) for t in (m.get("tags") or []) if isinstance(t, str)],
        "created_at": created, "updated_at": parse_time(m.get("updated_at")) or created, "path": path,
        # A note file can be edited by hand: keep only values the server itself would write.
        "status": quality.normalize_status(str(m.get("status") or "")) or "",
        "commit": quality.normalize_commit(str(m.get("commit") or "")) or "",
        "summarizer": str(m.get("summarizer") or ""),
        "supersedes": [s for s in (str(x).strip().lower() for x in (m.get("supersedes") or []) if isinstance(x, str))
                       if NOTE_ID.fullmatch(s)][:10],
    }


def _weight(n: dict) -> float:
    """Rank useful notes first: real summaries over prompt lists, live work over abandoned, recent over old."""
    w = 0.5 if n.get("summarizer") == "offline" else 1.0
    if n.get("status") == "abandoned":
        w *= 0.6
    t = n.get("updated_at") or n.get("created_at")
    if t:
        age_days = max(0.0, (now() - t).total_seconds() / 86400)
        w *= 1 / (1 + age_days / 120)  # a 4-month-old note counts half as much as today's
    return w


def _newest_first(n: dict):
    t = n["created_at"] or dt.datetime.min.replace(tzinfo=dt.timezone.utc)
    return -t.timestamp()


def _parse_query(query: str) -> tuple[list[str], list[str]]:
    """'litellm "budget portal" -kubernetes' -> include [litellm, budget portal], exclude [kubernetes]."""
    include, exclude = [], []
    for phrase_neg, phrase, word in re.findall(r'(-?)"([^"]+)"|(\S+)', query):
        term = (phrase or word).strip().lower()
        negative = phrase_neg == "-" or (word.startswith("-") and len(word) > 1)
        term = term.lstrip("-")
        if not term or term == "or" or len(term) < 2:
            continue
        (exclude if negative else include).append(term)
    return include, exclude


def _hits(term: str, text: str) -> int:
    """Occurrences of term at the start of a word, so 'budget' also matches 'budgets'."""
    return len(re.findall(r"(?<!\w)" + re.escape(term), text))


def _snippet(summary: str, terms: list[str]) -> str:
    for line in summary.splitlines():
        low = line.lower()
        for t in terms:
            i = low.find(t)
            if i >= 0:
                start = max(0, i - 60)
                piece = line[start:start + 200].strip()
                return re.sub("(?i)(" + re.escape(t) + ")", r"**\1**", piece, count=1)
    return summary[:200]


def _is_link(path: Path) -> bool:
    """A symlink, or a Windows junction (which Python does not count as a symlink)."""
    try:
        return path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction())
    except OSError:
        return True


def redact_url(text: str) -> str:
    """Hide a password or token written into a URL: https://user:token@host -> https://***@host."""
    return re.sub(r"(\b[a-z][a-z0-9+.-]*://)[^/@\s]+@", r"\1***@", str(text), flags=re.IGNORECASE)


def _last_line(text: str) -> str:
    lines = [ln.strip() for ln in (text or "").strip().splitlines() if ln.strip()]
    return redact_url(lines[-1][:200]) if lines else "no details"


# =========================================================================== postgres

class PostgresStore:
    """Notes in one Postgres table with weighted full-text search."""

    kind = "postgres"
    warning = ""

    def __init__(self, url: str, schema_sql: str):
        self.url = url
        self.schema_sql = schema_sql
        self._schema_ready = False

    def _connect(self):
        import psycopg
        from psycopg.rows import dict_row
        try:
            conn = psycopg.connect(self.url, row_factory=dict_row)
        except psycopg.OperationalError as e:
            raise StoreError("Cannot reach the team-context database. Is the Postgres container running? "
                             f"(in the mcp folder: docker compose up -d)  Details: {_last_line(str(e))}") from None
        if not self._schema_ready:
            with conn.transaction():  # (a plain `with conn:` would close the connection afterwards)
                conn.execute(self.schema_sql)
            self._schema_ready = True
        return conn

    @staticmethod
    def _int(note_id) -> int | None:
        s = str(note_id).strip().lstrip("#")
        return int(s) if s.isdigit() else None

    def _row(self, r: dict) -> dict:
        out = {**r, "id": str(r["id"]), "summarizer": "claude-session"}
        if "commit_sha" in out:
            out["commit"] = quality.normalize_commit(str(out.pop("commit_sha") or "")) or ""
        if "status" in out:
            out["status"] = quality.normalize_status(str(out["status"] or "")) or ""
        if "supersedes" in out:
            out["supersedes"] = [s for s in (str(x) for x in out["supersedes"] or []) if NOTE_ID.fullmatch(s)]
        return out

    def _enrich(self, conn, rows: list[dict]) -> list[dict]:
        ids = [int(r["id"]) for r in rows]
        if not ids:
            return rows
        feedback: dict[str, list[dict]] = {}
        for f in conn.execute("SELECT note_id, rater, rating, comment, at FROM feedback WHERE note_id = ANY(%s)",
                              (ids,)).fetchall():
            feedback.setdefault(str(f["note_id"]), []).append(
                {"rater": f["rater"], "rating": f["rating"], "comment": f["comment"], "at": f["at"]})
        replaced_by: dict[str, dict] = {}
        for n in conn.execute("SELECT id, title, supersedes FROM notes WHERE supersedes && %s::text[] "
                              "ORDER BY created_at", ([str(i) for i in ids],)).fetchall():
            for old in n["supersedes"]:
                if old != str(n["id"]):
                    replaced_by[old] = {"id": str(n["id"]), "title": n["title"]}
        wanted = sorted({s for r in rows for s in r.get("supersedes", [])})
        titles = {str(n["id"]): n["title"] for n in conn.execute(
            "SELECT id, title FROM notes WHERE id = ANY(%s)", ([int(s) for s in wanted],)).fetchall()} if wanted else {}
        return [{**r, "feedback": feedback.get(r["id"], []), "replaced_by": replaced_by.get(r["id"]),
                 "supersedes": [{"id": s, "title": titles[s]} for s in r.get("supersedes", []) if s in titles]}
                for r in rows]

    def exists(self, ids: list[str]) -> dict[str, dict]:
        nums = [n for n in (self._int(i) for i in ids) if n is not None]
        if not nums:
            return {}
        with self._connect() as conn:
            rows = conn.execute("SELECT id, title, author FROM notes WHERE id = ANY(%s)", (nums,)).fetchall()
        return {str(r["id"]): self._row(r) for r in rows}

    def rate(self, note_id: str, rater: str, rating: str, comment: str) -> str:
        nid = self._int(note_id)
        with self._connect() as conn:
            note = nid and conn.execute("SELECT title, author FROM notes WHERE id=%s", (nid,)).fetchone()
            if not note:
                raise StoreError(f"Note #{note_id} does not exist.")
            if note["author"] == rater:
                raise StoreError("You can't rate your own note. Update it instead (share_note with note_id).")
            conn.execute(
                """INSERT INTO feedback (note_id, rater, rating, comment) VALUES (%s, %s, %s, %s)
                   ON CONFLICT (note_id, rater) DO UPDATE SET rating=EXCLUDED.rating, comment=EXCLUDED.comment,
                   at=now()""", (nid, rater, rating, comment))
        return note["title"]

    def share(self, note: dict, note_id: str, author: str):
        with self._connect() as conn:
            if note_id:
                nid = self._int(note_id)
                row = nid and conn.execute(
                    """UPDATE notes SET title=%s, summary=%s, project=%s, branch=%s, files=%s, tags=%s,
                       status=%s, commit_sha=%s, supersedes=%s, updated_at=now()
                       WHERE id=%s AND author=%s RETURNING id""",
                    (note["title"], note["summary"], note["project"], note["branch"], note["files"],
                     note["tags"], note.get("status", ""), note.get("commit", ""), note.get("supersedes", []),
                     nid, author)).fetchone()
                if not row:
                    raise StoreError(f"Note #{note_id} does not exist or was written by someone else; "
                                     "you can only update your own notes.")
                return str(row["id"]), False, True
            row = conn.execute(
                """INSERT INTO notes (author, title, project, branch, summary, files, tags, status, commit_sha,
                                      supersedes)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id""",
                (author, note["title"], note["project"], note["branch"], note["summary"], note["files"],
                 note["tags"], note.get("status", ""), note.get("commit", ""),
                 note.get("supersedes", []))).fetchone()
        return str(row["id"]), True, True

    def status(self) -> dict:
        with self._connect() as conn:
            row = conn.execute("SELECT count(*) AS notes, count(DISTINCT project) AS projects, "
                               "current_setting('server_version') AS server FROM notes").fetchone()
        return {"storage": "postgres", "database": redact_url(self.url) if "://" in self.url else "(configured)",
                "postgres_version": row["server"], "synced": True, "notes": row["notes"],
                "projects": row["projects"]}

    def in_project(self, project: str) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute("SELECT id, title, author, status, created_at FROM notes "
                                "WHERE lower(project) = lower(%s)", (project,)).fetchall()
        return [self._row(r) for r in rows]

    def search(self, query: str, project: str, author: str, limit: int) -> list[dict]:
        where, params = [], []
        if project:
            where.append("lower(project) = lower(%s)")
            params.append(project)
        if author:
            where.append("author ILIKE %s")
            params.append("%" + author.replace("%", r"\%").replace("_", r"\_") + "%")
        with self._connect() as conn:
            # Same weighting as the git store: live work over abandoned, recent over old.
            weight = ("(CASE WHEN status = 'abandoned' THEN 0.6 ELSE 1 END)"
                      " / (1 + extract(epoch FROM now() - updated_at) / 86400 / 120)")
            if query.strip():
                sql = f"""
                    SELECT id, title, author, project, created_at, status, supersedes,
                           ts_rank(search, tsq) * {weight} AS score,
                           ts_headline('english', summary, tsq,
                                       'StartSel=**,StopSel=**,MaxWords=30,MinWords=12,MaxFragments=1') AS snippet
                    FROM notes, websearch_to_tsquery('english', %s) AS tsq
                    WHERE search @@ tsq {''.join(' AND ' + w for w in where)}
                    ORDER BY score DESC, created_at DESC LIMIT %s"""
                rows = conn.execute(sql, [query, *params, limit]).fetchall()
            else:
                sql = f"""
                    SELECT id, title, author, project, created_at, status, supersedes, {weight} AS score,
                           left(summary, 200) AS snippet
                    FROM notes {('WHERE ' + ' AND '.join(where)) if where else ''}
                    ORDER BY created_at DESC LIMIT %s"""
                rows = conn.execute(sql, [*params, limit]).fetchall()
            return self._enrich(conn, [{**self._row(r), "score": float(r["score"] or 0)} for r in rows])

    def get(self, ids: list[str]) -> list[dict]:
        nums = [n for n in (self._int(i) for i in ids) if n is not None]
        if not nums:
            return []
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM notes WHERE id = ANY(%s) ORDER BY created_at DESC", (nums,)).fetchall()
            return self._enrich(conn, [self._row(r) for r in rows])

    def projects(self) -> list[dict]:
        with self._connect() as conn:
            return conn.execute(
                """SELECT project, count(*) AS n, max(created_at) AS latest, count(DISTINCT author) AS people
                   FROM notes GROUP BY project ORDER BY latest DESC""").fetchall()

    def delete(self, note_id: str, author: str) -> str | None:
        nid = self._int(note_id)
        if nid is None:
            return None
        with self._connect() as conn:
            row = conn.execute("DELETE FROM notes WHERE id=%s AND author=%s RETURNING title", (nid, author)).fetchone()
        return row["title"] if row else None
