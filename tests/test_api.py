"""Unit tests for ipmapper.api. Every HTTP call is mocked: no network needed."""

import unittest
from unittest.mock import MagicMock, patch

import requests

from ipmapper import api

SAMPLE_GEO = {
    "ip": "8.8.8.8",
    "version": "IPv4",
    "city": "Mountain View",
    "region": "California",
    "country_name": "United States",
    "country_code": "US",
    "postal": "94043",
    "latitude": 37.42301,
    "longitude": -122.083352,
    "timezone": "America/Los_Angeles",
    "utc_offset": "-0800",
    "asn": "AS15169",
    "org": "GOOGLE",
}


def fake_response(status=200, body=None, bad_json=False):
    response = MagicMock()
    response.status_code = status
    if bad_json:
        response.json.side_effect = ValueError("no JSON")
    else:
        response.json.return_value = body if body is not None else {}
    return response


class ValidateIpTests(unittest.TestCase):
    def test_accepts_public_ipv4(self):
        self.assertEqual(api.validate_public_ip("8.8.8.8"), "8.8.8.8")

    def test_accepts_public_ipv6_and_normalises_it(self):
        self.assertEqual(
            api.validate_public_ip("2001:4860:4860:0000::8888"),
            "2001:4860:4860::8888",
        )

    def test_strips_whitespace(self):
        self.assertEqual(api.validate_public_ip("  1.1.1.1 "), "1.1.1.1")

    def test_rejects_malformed_address(self):
        with self.assertRaises(api.GeoLookupError):
            api.validate_public_ip("999.1.1.1")

    def test_rejects_private_address(self):
        for private in ("192.168.1.10", "10.0.0.1", "127.0.0.1", "fe80::1"):
            with self.subTest(ip=private), self.assertRaises(api.GeoLookupError):
                api.validate_public_ip(private)


class ParseGeoTests(unittest.TestCase):
    def test_parses_all_fields(self):
        record = api.parse_geo(SAMPLE_GEO)
        self.assertEqual(record.city, "Mountain View")
        self.assertEqual(record.country, "United States")
        self.assertAlmostEqual(record.latitude, 37.42301)
        self.assertEqual(record.org, "GOOGLE")

    def test_missing_fields_become_dashes(self):
        record = api.parse_geo({"ip": "1.1.1.1"})
        self.assertEqual(record.city, "-")
        self.assertEqual(record.latitude, 0.0)

    def test_version_inferred_when_absent(self):
        self.assertEqual(api.parse_geo({"ip": "2606:4700::1111"}).version, "IPv6")
        self.assertEqual(api.parse_geo({"ip": "1.1.1.1"}).version, "IPv4")

    def test_error_body_raises(self):
        with self.assertRaises(api.GeoLookupError) as ctx:
            api.parse_geo({"error": True, "reason": "Reserved IP Address", "ip": "x"})
        self.assertIn("Reserved IP Address", str(ctx.exception))


@patch("ipmapper.api.requests.get")
class HttpTests(unittest.TestCase):
    def test_lookup_calls_ipapi_over_https(self, mock_get):
        mock_get.return_value = fake_response(body=SAMPLE_GEO)
        record = api.lookup("8.8.8.8")
        url = mock_get.call_args.args[0]
        self.assertEqual(url, "https://ipapi.co/8.8.8.8/json/")
        self.assertIn("timeout", mock_get.call_args.kwargs)
        self.assertEqual(record.ip, "8.8.8.8")

    def test_private_ip_never_reaches_the_api(self, mock_get):
        with self.assertRaises(api.GeoLookupError):
            api.lookup("192.168.0.1")
        mock_get.assert_not_called()

    def test_rate_limit_is_reported(self, mock_get):
        mock_get.return_value = fake_response(status=429)
        with self.assertRaises(api.GeoLookupError) as ctx:
            api.lookup("8.8.8.8")
        self.assertIn("429", str(ctx.exception))

    def test_server_error_is_reported(self, mock_get):
        mock_get.return_value = fake_response(status=503)
        with self.assertRaises(api.GeoLookupError):
            api.lookup("8.8.8.8")

    def test_invalid_json_is_reported(self, mock_get):
        mock_get.return_value = fake_response(bad_json=True)
        with self.assertRaises(api.GeoLookupError):
            api.lookup("8.8.8.8")

    def test_network_failure_is_reported(self, mock_get):
        mock_get.side_effect = requests.exceptions.ConnectionError("down")
        with self.assertRaises(api.GeoLookupError):
            api.lookup("8.8.8.8")

    def test_get_public_ipv4(self, mock_get):
        mock_get.return_value = fake_response(body={"ip": "203.0.113.5"})
        self.assertEqual(api.get_public_ipv4(), "203.0.113.5")
        self.assertEqual(mock_get.call_args.args[0], api.IPV4_URL)

    def test_missing_ipv6_returns_none(self, mock_get):
        mock_get.side_effect = requests.exceptions.ConnectionError("no IPv6 route")
        self.assertIsNone(api.get_public_ipv6())

    def test_lookup_many_keeps_going_after_a_bad_ip(self, mock_get):
        mock_get.return_value = fake_response(body=SAMPLE_GEO)
        records, errors = api.lookup_many(["8.8.8.8", "not-an-ip", "10.0.0.1"])
        self.assertEqual(len(records), 1)
        self.assertEqual(len(errors), 2)


class LookupSelfTests(unittest.TestCase):
    @patch("ipmapper.api.lookup")
    @patch("ipmapper.api.get_public_ipv6", return_value=None)
    @patch("ipmapper.api.get_public_ipv4", return_value="8.8.8.8")
    def test_ipv4_only_network_adds_a_note(self, _v4, _v6, mock_lookup):
        mock_lookup.return_value = api.parse_geo(SAMPLE_GEO)
        records, notes = api.lookup_self()
        self.assertEqual(len(records), 1)
        self.assertIn("IPv6", notes[0])

    @patch("ipmapper.api.lookup")
    @patch("ipmapper.api.get_public_ipv6", return_value="2001:4860:4860::8888")
    @patch("ipmapper.api.get_public_ipv4", return_value="8.8.8.8")
    def test_dual_stack_network_returns_two_records(self, _v4, _v6, mock_lookup):
        mock_lookup.return_value = api.parse_geo(SAMPLE_GEO)
        records, notes = api.lookup_self()
        self.assertEqual(len(records), 2)
        self.assertEqual(notes, [])


if __name__ == "__main__":
    unittest.main()
