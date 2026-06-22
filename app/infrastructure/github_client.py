import subprocess
import time
from pathlib import Path

import requests

from app.core.config import settings

_API = "https://api.github.com"

_GITIGNORE = """\
__pycache__/
*.pyc
*.pyo
.venv/
venv/
.env
*.db
*.sqlite
.DS_Store
node_modules/
"""


def _headers() -> dict:
    return {
        "Authorization": f"Bearer {settings.github_token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def _git(cwd: str, *args: str) -> str:
    result = subprocess.run(
        ["git"] + list(args),
        cwd=cwd,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {result.stderr.strip()}")
    return result.stdout.strip()


def _remote_url(full_name: str) -> str:
    return f"https://{settings.github_token}@github.com/{full_name}.git"


def create_repo(name: str, private: bool = True) -> str:
    """Create GitHub repo, return full_name (username/repo)."""
    r = requests.post(
        f"{_API}/user/repos",
        json={"name": name, "private": private, "auto_init": False},
        headers=_headers(),
        timeout=30,
    )
    if r.status_code == 422:
        # Repo already exists — use it
        return f"{settings.github_username}/{name}"
    r.raise_for_status()
    return r.json()["full_name"]


def open_pr(full_name: str, branch: str, title: str, body: str = "") -> str:
    """Open a PR, return its HTML URL."""
    r = requests.post(
        f"{_API}/repos/{full_name}/pulls",
        json={"title": title, "body": body, "head": branch, "base": "main"},
        headers=_headers(),
        timeout=30,
    )
    r.raise_for_status()
    return r.json()["html_url"]


def init_and_push(project_dir: str, full_name: str, commit_msg: str = "Initial generation") -> None:
    """Init local git repo, commit all files, push to GitHub."""
    # Write .gitignore
    gi = Path(project_dir) / ".gitignore"
    if not gi.exists():
        gi.write_text(_GITIGNORE, encoding="utf-8")

    _git(project_dir, "init")
    # Set default branch to main regardless of git config
    _git(project_dir, "symbolic-ref", "HEAD", "refs/heads/main")
    _git(project_dir, "config", "user.email", f"{settings.github_username}@users.noreply.github.com")
    _git(project_dir, "config", "user.name", settings.github_username)
    _git(project_dir, "add", ".")
    _git(project_dir, "commit", "-m", commit_msg)
    _git(project_dir, "remote", "add", "origin", _remote_url(full_name))
    _git(project_dir, "push", "-u", "origin", "main")


def push_branch_and_pr(
    project_dir: str,
    full_name: str,
    branch: str,
    files: list[dict],
    commit_msg: str,
    pr_title: str,
    pr_body: str = "",
) -> str:
    """Create branch, write files, push, open PR. Returns PR URL."""
    base = Path(project_dir)

    _git(project_dir, "config", "user.email", f"{settings.github_username}@users.noreply.github.com")
    _git(project_dir, "config", "user.name", settings.github_username)
    _git(project_dir, "checkout", "main")
    _git(project_dir, "checkout", "-b", branch)

    for f in files:
        dest = base / f["path"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(f["content"], encoding="utf-8")

    _git(project_dir, "add", ".")
    _git(project_dir, "commit", "-m", commit_msg)
    _git(project_dir, "push", "origin", branch)

    # Return to main so working dir stays clean
    _git(project_dir, "checkout", "main")

    return open_pr(full_name, branch, pr_title, pr_body)
