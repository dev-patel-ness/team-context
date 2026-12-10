"""Set up the team-context MCP server for one person.

    py install.py --author "Your Name" --project-dir "<path to a project>" [--skills] [--storage git|postgres]

1. Creates mcp/.venv and installs the server's packages.
2. git storage (default): checks you can reach the team repository.
   postgres storage: saves --database-url to mcp/.env (git-ignored), or uses the local container.
3. Adds the team-context server to <project-dir>/.mcp.json (other servers there are kept).
   Claude Code asks you to approve it the first time you open that project.
4. With --skills: copies /share-session and /import-context to ~/.claude/skills/ (all projects).

Prints what it changes. Run it again to update; it only touches the team-context entry.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VENV_PY = HERE / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
SKILLS = ("share-session", "import-context")


def ensure_venv():
    if not VENV_PY.exists():
        print("Creating mcp/.venv ...")
        subprocess.run([sys.executable, "-m", "venv", str(HERE / ".venv")], check=True)
    print("Installing packages from requirements.txt ...")
    subprocess.run([str(VENV_PY), "-m", "pip", "install", "-q", "-r", str(HERE / "requirements.txt")], check=True)


def save_database_url(database_url: str):
    """Keep the connection string (it holds a password) in mcp/.env, which git ignores, never in .mcp.json."""
    env_path = HERE / ".env"
    lines = env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []
    lines = [ln for ln in lines if not ln.strip().startswith("DATABASE_URL=")] + [f"DATABASE_URL={database_url}"]
    env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    ignored = subprocess.run(["git", "-C", str(HERE), "check-ignore", "-q", str(env_path)]).returncode == 0
    print(f"Saved the database connection to {env_path}" + ("" if ignored else "  WARNING: git does not ignore this file"))


def check_git_access(url: str | None) -> bool:
    """Can this PC reach the team's notes repository? (No password prompts: just yes or no.)"""
    if not url:
        r = subprocess.run(["git", "-C", str(HERE), "remote", "get-url", "origin"], capture_output=True, text=True)
        url = r.stdout.strip()
    if not url:
        print("Could not tell which repository holds the notes: pass --repo-url.")
        return False
    r = subprocess.run(["git", "ls-remote", "--heads", url], capture_output=True, text=True, timeout=60,
                       env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    if r.returncode:
        detail = (r.stderr.strip().splitlines() or ["no details"])[-1]
        print(f"Cannot reach the notes repository {url}: {detail}\n"
              "  Check that you were invited to the repository and that `git clone` works for you.")
        return False
    print(f"Notes repository OK: {url}")
    return True


def write_mcp_json(project_dir: Path, author: str, env_extra: dict):
    path = project_dir / ".mcp.json"
    config = {}
    if path.exists():
        try:
            config = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            sys.exit(f"{path} is not valid JSON; fix or move it first.")
    # No secrets in here: the server reads its database settings from mcp/.env.
    config.setdefault("mcpServers", {})["team-context"] = {
        "command": str(VENV_PY),
        "args": [str(HERE / "server.py")],
        "env": {"CTXSHARE_AUTHOR": author, **env_extra},
    }
    path.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote the team-context server to {path}")


def copy_skills():
    target_root = Path.home() / ".claude" / "skills"
    for name in SKILLS:
        target = target_root / name
        target.mkdir(parents=True, exist_ok=True)
        shutil.copy2(HERE / "skills" / name / "SKILL.md", target / "SKILL.md")
        print(f"Installed /{name} -> {target / 'SKILL.md'}")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--author", required=True, help="your name, shown on the notes you share")
    p.add_argument("--project-dir", required=True, help="project folder whose .mcp.json gets the server")
    p.add_argument("--storage", choices=("git", "postgres"), default="git",
                   help="where notes are kept (default: git, the team-context repository)")
    p.add_argument("--repo-url", help="git storage: the notes repository (default: where this folder was cloned from)")
    p.add_argument("--database-url", help="postgres storage: postgresql://user:pass@host:port/db (default: the local container)")
    p.add_argument("--skills", action="store_true", help="also install /share-session and /import-context")
    p.add_argument("--skip-packages", action="store_true", help="don't create the venv or install packages")
    args = p.parse_args()

    project_dir = Path(args.project_dir).resolve()
    if not project_dir.is_dir():
        sys.exit(f"Project folder not found: {project_dir}")
    env_extra = {"CTXSHARE_STORAGE": args.storage}
    if args.storage == "git":
        if args.repo_url:
            env_extra["CTXSHARE_REPO_URL"] = args.repo_url
        check_git_access(args.repo_url)
    elif args.database_url:
        save_database_url(args.database_url)
    elif not (HERE / ".env").exists():
        print("No mcp/.env found: copy .env.example to .env and set POSTGRES_PASSWORD, or pass --database-url.")
    if not args.skip_packages:
        ensure_venv()
    write_mcp_json(project_dir, args.author, env_extra)
    if args.skills:
        copy_skills()
    print("\nDone. Open a new Claude Code session in the project, approve the team-context server, "
          "then try /import-context or /share-session.")


if __name__ == "__main__":
    main()
