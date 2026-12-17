"""Keeps a JSON history of builds and deployments so the team can track them."""

import json
import os
from datetime import datetime, timezone

DEFAULT_HISTORY_FILE = "build-history.json"
MAX_ENTRIES = 200


def history_path():
    """Jenkins sets TRACKER_HISTORY to a folder outside the workspace so it persists."""
    return os.environ.get("TRACKER_HISTORY", DEFAULT_HISTORY_FILE)


def load(path=None):
    path = path or history_path()
    if not os.path.exists(path):
        return []
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return []
    return data if isinstance(data, list) else []


def record(info, status, tests, deployed, path=None, now=None):
    """Append one build to the history file and return the new entry."""
    path = path or history_path()
    now = now or datetime.now(timezone.utc)
    entry = {
        "time": now.isoformat(timespec="seconds"),
        "build": info.number,
        "branch": info.branch,
        "commit": info.short_commit,
        "author": info.author,
        "message": info.message,
        "status": status,
        "tests_passed": tests.passed if tests.found else None,
        "tests_total": tests.total if tests.found else None,
        "deployed": deployed,
    }
    entries = load(path)
    entries.append(entry)
    entries = entries[-MAX_ENTRIES:]
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(entries, handle, indent=2)
    return entry


def last_deployment(entries):
    """The most recent build that was deployed, or None."""
    for entry in reversed(entries):
        if entry.get("deployed"):
            return entry
    return None
