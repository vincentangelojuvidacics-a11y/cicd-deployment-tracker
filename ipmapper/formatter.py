"""Turns GeoRecords into a colored CLI table or a plain-text summary."""

from rich.console import Console
from rich.table import Table

COLUMNS = [
    ("IP address", "ip", "bold cyan"),
    ("Version", "version", "magenta"),
    ("City", "city", "green"),
    ("Region", "region", "green"),
    ("Country", "country", "green"),
    ("Lat, Long", None, "yellow"),
    ("Timezone", "timezone", "blue"),
    ("ISP / Org", "org", "white"),
    ("ASN", "asn", "white"),
]


def coordinates(record):
    """Format latitude and longitude to 4 decimal places (about 11 m)."""
    return f"{record.latitude:.2f}, {record.longitude:.2f}"


def build_table(records, title="IP Geolocation Results"):
    """Return a rich Table with one row per record."""
    table = Table(title=title, header_style="bold white on dark_blue")
    for header, _, style in COLUMNS:
        table.add_column(header, style=style)
    for record in records:
        row = []
        for _, field, _ in COLUMNS:
            row.append(coordinates(record) if field is None else str(getattr(record, field)))
        table.add_row(*row)
    return table


def summary_text(records, notes=()):
    """Plain-text summary used for Webex messages (Markdown)."""
    lines = ["**IP Geolocation and Network Mapper report**"]
    for r in records:
        lines.append(
            f"- `{r.ip}` ({r.version}): {r.city}, {r.region}, {r.country} "
            f"[{coordinates(r)}], ISP {r.org} ({r.asn})"
        )
    for note in notes:
        lines.append(f"- Note: {note}")
    return "\n".join(lines)


def print_report(records, notes=(), errors=(), console=None):
    """Print the table, then any notes (yellow) and errors (red)."""
    console = console or Console()
    if records:
        console.print(build_table(records))
    for note in notes:
        console.print(f"[yellow]Note:[/yellow] {note}")
    for error in errors:
        console.print(f"[bold red]Error:[/bold red] {error}")
