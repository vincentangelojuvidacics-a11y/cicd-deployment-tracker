"""REST API client functions for ipify and ipapi.co.

Every request goes over HTTPS with a timeout, and every response is
checked before its JSON is trusted. Network calls live only in this
module so the unit tests can mock them in one place.
"""

import ipaddress
from dataclasses import asdict, dataclass

import requests

IPV4_URL = "https://api.ipify.org?format=json"
IPV6_URL = "https://api6.ipify.org?format=json"
GEO_URL = "https://ipapi.co/{ip}/json/"
TIMEOUT = 10  # seconds
HEADERS = {"User-Agent": "cicd-deployment-tracker/1.0"}


class GeoLookupError(Exception):
    """Raised when an address cannot be looked up or the API fails."""


@dataclass
class GeoRecord:
    """The fields of one ipapi.co response that the app displays."""

    ip: str
    version: str
    city: str
    region: str
    country: str
    country_code: str
    postal: str
    latitude: float
    longitude: float
    timezone: str
    utc_offset: str
    asn: str
    org: str

    def to_dict(self):
        return asdict(self)


def validate_public_ip(value):
    """Return the address as a string if it is a valid public IP.

    Raises GeoLookupError for malformed, private, loopback or reserved
    addresses, because ipapi.co cannot place them on a map.
    """
    try:
        addr = ipaddress.ip_address(str(value).strip())
    except ValueError:
        raise GeoLookupError(f"'{value}' is not a valid IPv4 or IPv6 address")
    if not addr.is_global:
        raise GeoLookupError(
            f"{addr} is a private or reserved address and has no public location"
        )
    return str(addr)


def _rate_limit_message(url, response):
    """Explain an HTTP 429 reply: which service refused and when to retry."""
    host = url.split("/")[2]
    wait = response.headers.get("Retry-After")
    if isinstance(wait, str) and wait.strip().isdigit():
        when = f"in {wait.strip()} seconds"
    else:
        when = "in a minute or two"
    return (
        f"{host} rate limit reached (HTTP 429): too many lookups from this "
        f"network. Try again {when}."
    )


def _get_json(url):
    """GET a URL and return its JSON body, raising GeoLookupError on failure."""
    try:
        response = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
    except requests.exceptions.RequestException as exc:
        raise GeoLookupError(f"Network error calling {url}: {exc}")

    if response.status_code == 429:
        raise GeoLookupError(_rate_limit_message(url, response))
    if response.status_code != 200:
        raise GeoLookupError(f"{url} returned HTTP {response.status_code}")

    try:
        return response.json()
    except ValueError:
        raise GeoLookupError(f"{url} did not return valid JSON")


def get_public_ipv4():
    """Return this host's public IPv4 address from ipify."""
    return _get_json(IPV4_URL)["ip"]


def get_public_ipv6():
    """Return this host's public IPv6 address, or None if it has none.

    api6.ipify.org only answers over IPv6, so the request fails on
    networks without IPv6. That is expected, not an error.
    """
    try:
        return _get_json(IPV6_URL)["ip"]
    except GeoLookupError:
        return None


def parse_geo(data):
    """Turn an ipapi.co JSON body into a GeoRecord.

    ipapi.co reports some errors with HTTP 200 and {"error": true}, so the
    body itself is checked as well as the status code.
    """
    if data.get("error"):
        reason = data.get("reason", "Unknown error")
        raise GeoLookupError(f"ipapi.co error for {data.get('ip', '?')}: {reason}")

    ip = data.get("ip", "")
    version = data.get("version") or ("IPv6" if ":" in ip else "IPv4")
    return GeoRecord(
        ip=ip,
        version=version,
        city=data.get("city") or "-",
        region=data.get("region") or "-",
        country=data.get("country_name") or "-",
        country_code=data.get("country_code") or "-",
        postal=data.get("postal") or "-",
        latitude=float(data.get("latitude") or 0.0),
        longitude=float(data.get("longitude") or 0.0),
        timezone=data.get("timezone") or "-",
        utc_offset=data.get("utc_offset") or "-",
        asn=data.get("asn") or "-",
        org=data.get("org") or "-",
    )


def lookup(ip):
    """Validate an address, query ipapi.co and return a GeoRecord."""
    ip = validate_public_ip(ip)
    return parse_geo(_get_json(GEO_URL.format(ip=ip)))


def lookup_many(ips):
    """Look up several addresses; return (records, errors).

    One bad address does not stop the rest: its error message is
    collected and the loop moves on.
    """
    records, errors = [], []
    for ip in ips:
        try:
            records.append(lookup(ip))
        except GeoLookupError as exc:
            errors.append(str(exc))
    return records, errors


def lookup_self():
    """Look up this host's own IPv4 and (if present) IPv6 addresses.

    Returns (records, notes); notes explains anything that could not be
    looked up, such as a missing IPv6 address.
    """
    records, notes = [], []
    records.append(lookup(get_public_ipv4()))
    ipv6 = get_public_ipv6()
    if ipv6:
        records.append(lookup(ipv6))
    else:
        notes.append("No public IPv6 address: this network does not provide IPv6.")
    return records, notes
