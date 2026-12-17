"""Builds the Webex Markdown message for a build and posts it."""

from ipmapper.webex import send_message

ICONS = {"SUCCESS": "✅", "FAILURE": "❌", "UNSTABLE": "⚠️", "ABORTED": "⏹️"}
MAX_FAILED_SHOWN = 5


def build_message(info, status, tests, failed_stage=None, deployed=False):
    """Return the Markdown text that the tracker posts to Webex."""
    icon = ICONS.get(status, "ℹ️")
    commit = info.short_commit
    if info.commit_url:
        commit = f"[{commit}]({info.commit_url})"

    lines = [
        f"{icon} **Build {status}**: {info.job} #{info.number} on `{info.branch}`",
        f"- **Commit:** {commit} by **{info.author}**: {info.message}",
    ]

    if tests.found:
        lines.append(
            f"- **Unit tests:** {tests.passed}/{tests.total} passed"
            f" ({tests.failures} failed, {tests.errors} errors) in {tests.seconds:.1f}s"
        )
        for name in tests.failed_tests[:MAX_FAILED_SHOWN]:
            lines.append(f"  - failed: `{name}`")
        hidden = len(tests.failed_tests) - MAX_FAILED_SHOWN
        if hidden > 0:
            lines.append(f"  - and {hidden} more")
    else:
        lines.append("- **Unit tests:** did not run")

    if status != "SUCCESS" and failed_stage:
        lines.append(f"- **Failed stage:** {failed_stage}")
    if deployed:
        lines.append(f"- 🚀 **Deployed** {info.short_commit} from `{info.branch}`")
    if info.url:
        lines.append(f"- [Open build in Jenkins]({info.url})")
    return "\n".join(lines)


def notify(info, status, tests, failed_stage=None, deployed=False, sender=None):
    """Post the build message to Webex and return the message ID."""
    sender = sender or send_message
    return sender(build_message(info, status, tests, failed_stage, deployed))
