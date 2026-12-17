"""Command-line entry point.

    python -m tracker notify --status SUCCESS --junit test-results/junit.xml
    python -m tracker notify --status FAILURE --stage Lint
    python -m tracker history --limit 10
"""

import argparse
import sys

from rich.console import Console
from rich.table import Table

from ipmapper.webex import WebexError
from tracker import build_info, history, junit, notifier

COLUMNS = ("Time (UTC)", "Build", "Branch", "Commit", "Author", "Tests", "Status", "Deployed")
STATUS_STYLES = {"SUCCESS": "green", "FAILURE": "red", "UNSTABLE": "yellow"}


def cmd_notify(args):
    info = build_info.from_environment()
    tests = junit.parse_junit(args.junit)
    status = args.status.upper()
    if status == "SUCCESS" and tests.found and not tests.ok:
        status = "FAILURE"
    history.record(info, status, tests, args.deployed)
    if args.dry_run:
        print(notifier.build_message(info, status, tests, args.stage, args.deployed))
        return 0
    try:
        notifier.notify(info, status, tests, args.stage, args.deployed)
    except WebexError as exc:
        # A Webex problem must never hide the real build result.
        print(f"Webex notification failed: {exc}", file=sys.stderr)
        return 1
    print(f"Posted build #{info.number} ({status}) to Webex.")
    return 0


def cmd_history(args, console=None):
    console = console or Console()
    entries = history.load()[-args.limit:]
    if not entries:
        console.print("No builds recorded yet.")
        return 0
    table = Table(title="CI/CD build history")
    for column in COLUMNS:
        table.add_column(column)
    for entry in reversed(entries):
        tests = "-"
        if entry["tests_total"] is not None:
            tests = f"{entry['tests_passed']}/{entry['tests_total']}"
        style = STATUS_STYLES.get(entry["status"], "white")
        table.add_row(
            entry["time"], f"#{entry['build']}", entry["branch"], entry["commit"],
            entry["author"], tests, f"[{style}]{entry['status']}[/{style}]",
            "yes" if entry["deployed"] else "",
        )
    console.print(table)
    last = history.last_deployment(entries)
    if last:
        console.print(
            f"Last deployment: build #{last['build']} ({last['commit']}) at {last['time']}"
        )
    return 0


def build_parser():
    parser = argparse.ArgumentParser(prog="tracker", description="CI/CD deployment tracker")
    sub = parser.add_subparsers(dest="command", required=True)

    notify = sub.add_parser("notify", help="record a build and post it to Webex")
    notify.add_argument("--status", required=True, help="Jenkins result: SUCCESS, FAILURE, ...")
    notify.add_argument("--junit", default="test-results/junit.xml", help="JUnit report path")
    notify.add_argument("--stage", help="stage that failed, if any")
    notify.add_argument("--deployed", action="store_true", help="this build was deployed")
    notify.add_argument("--dry-run", action="store_true", help="print the message, do not send")

    hist = sub.add_parser("history", help="show recent builds")
    hist.add_argument("--limit", type=int, default=10)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.command == "notify":
        return cmd_notify(args)
    return cmd_history(args)


if __name__ == "__main__":
    sys.exit(main())
