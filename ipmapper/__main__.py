"""Command-line entry point.

Examples:
    python -m ipmapper                      # look up this host's IPv4/IPv6
    python -m ipmapper 8.8.8.8 1.1.1.1      # look up specific addresses
    python -m ipmapper 8.8.8.8 --json       # raw JSON output
    python -m ipmapper --webex              # also post a summary to Webex
    python -m ipmapper --web                # start the web dashboard
"""

import argparse
import json
import sys

from rich.console import Console

from . import api, formatter, webex


def build_parser():
    parser = argparse.ArgumentParser(
        prog="ipmapper",
        description="Geolocate public IPv4/IPv6 addresses using ipify and ipapi.co.",
    )
    parser.add_argument("ips", nargs="*", help="IP addresses to look up (default: your own)")
    parser.add_argument("--json", action="store_true", help="print JSON instead of a table")
    parser.add_argument("--webex", action="store_true", help="post a summary to Webex Teams")
    parser.add_argument("--web", action="store_true", help="start the web dashboard")
    parser.add_argument("--port", type=int, default=5000, help="dashboard port (default 5000)")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    console = Console()

    if args.web:
        from .dashboard import create_app
        create_app().run(host="127.0.0.1", port=args.port)
        return 0

    notes, errors = [], []
    try:
        if args.ips:
            records, errors = api.lookup_many(args.ips)
        else:
            records, notes = api.lookup_self()
    except api.GeoLookupError as exc:
        console.print(f"[bold red]Error:[/bold red] {exc}")
        return 1

    if args.json:
        print(json.dumps([r.to_dict() for r in records], indent=2))
    else:
        formatter.print_report(records, notes, errors, console=console)

    if args.webex and records:
        try:
            webex.send_message(formatter.summary_text(records, notes))
            console.print("[green]Summary posted to Webex Teams.[/green]")
        except webex.WebexError as exc:
            console.print(f"[bold red]Webex error:[/bold red] {exc}")
            return 1

    return 0 if records else 1


if __name__ == "__main__":
    sys.exit(main())
