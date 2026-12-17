"""Collects commit and build details from Jenkins environment variables and Git."""

import os
import subprocess
from dataclasses import dataclass

GIT_LOG_FORMAT = "%an%x1f%ae%x1f%s"
SEPARATOR = "\x1f"


@dataclass
class BuildInfo:
    """One Jenkins build of one GitHub commit."""

    job: str
    number: str
    url: str
    branch: str
    commit: str
    author: str
    email: str
    message: str
    repo_url: str

    @property
    def short_commit(self):
        return self.commit[:7] if self.commit else "unknown"

    @property
    def commit_url(self):
        """Link to the commit on GitHub, or an empty string if unknown."""
        if not self.repo_url or not self.commit:
            return ""
        return f"{github_web_url(self.repo_url)}/commit/{self.commit}"


def github_web_url(repo_url):
    """Turn a clone URL (https or ssh, with or without .git) into a web URL."""
    url = repo_url.strip()
    if url.startswith("git@github.com:"):
        url = "https://github.com/" + url[len("git@github.com:"):]
    if url.endswith(".git"):
        url = url[:-4]
    return url.rstrip("/")


def clean_branch(branch):
    """Jenkins reports 'origin/main'; show it as 'main'."""
    return branch.split("/", 1)[1] if branch.startswith("origin/") else branch


def read_commit(commit="HEAD", runner=subprocess.run):
    """Return (author, email, message) of a commit using 'git log'."""
    result = runner(
        ["git", "log", "-1", f"--format={GIT_LOG_FORMAT}", commit],
        capture_output=True,
        text=True,
        timeout=10,
    )
    if result.returncode != 0 or SEPARATOR not in result.stdout:
        return "unknown", "", "(commit message unavailable)"
    author, email, message = result.stdout.strip().split(SEPARATOR, 2)
    return author, email, message


def from_environment(env=None, runner=subprocess.run):
    """Build a BuildInfo from the variables Jenkins sets for each build."""
    env = os.environ if env is None else env
    commit = env.get("GIT_COMMIT", "")
    author, email, message = read_commit(commit or "HEAD", runner=runner)
    return BuildInfo(
        job=env.get("JOB_NAME", "local"),
        number=env.get("BUILD_NUMBER", "0"),
        url=env.get("BUILD_URL", ""),
        branch=clean_branch(env.get("GIT_BRANCH", "main")),
        commit=commit,
        author=author,
        email=email,
        message=message,
        repo_url=env.get("GIT_URL", ""),
    )
