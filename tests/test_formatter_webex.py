"""Unit tests for the formatter, the Webex client, the CLI and the dashboard."""

import io
import os
import unittest
from unittest.mock import MagicMock, patch

from rich.console import Console

from ipmapper import __main__ as cli
from ipmapper import api, formatter, webex
from ipmapper.dashboard import create_app
from tests.test_api import SAMPLE_GEO

RECORD = api.parse_geo(SAMPLE_GEO)


class FormatterTests(unittest.TestCase):
    def test_coordinates_use_four_decimals(self):
        self.assertEqual(formatter.coordinates(RECORD), "37.4230, -122.0834")

    def test_table_has_one_row_per_record(self):
        table = formatter.build_table([RECORD, RECORD])
        self.assertEqual(table.row_count, 2)
        self.assertEqual(len(table.columns), len(formatter.COLUMNS))

    def test_summary_mentions_ip_city_and_notes(self):
        text = formatter.summary_text([RECORD], ["No public IPv6 address"])
        self.assertIn("8.8.8.8", text)
        self.assertIn("Mountain View", text)
        self.assertIn("No public IPv6 address", text)

    def test_print_report_shows_errors(self):
        buffer = io.StringIO()
        console = Console(file=buffer, width=200, color_system=None)
        formatter.print_report([RECORD], errors=["bad ip"], console=console)
        self.assertIn("Mountain View", buffer.getvalue())
        self.assertIn("bad ip", buffer.getvalue())


class WebexTests(unittest.TestCase):
    @patch.dict(os.environ, {}, clear=True)
    def test_missing_settings_raise(self):
        with self.assertRaises(webex.WebexError):
            webex.get_settings()

    @patch("ipmapper.webex.requests.post")
    def test_send_message_posts_markdown_with_bearer_token(self, mock_post):
        mock_post.return_value = MagicMock(status_code=200, json=lambda: {"id": "msg1"})
        msg_id = webex.send_message("hello", token="TOKEN", room_id="ROOM")
        self.assertEqual(msg_id, "msg1")
        kwargs = mock_post.call_args.kwargs
        self.assertEqual(mock_post.call_args.args[0], "https://webexapis.com/v1/messages")
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer TOKEN")
        self.assertEqual(kwargs["json"], {"roomId": "ROOM", "markdown": "hello"})

    @patch("ipmapper.webex.requests.post")
    def test_send_message_failure_raises(self, mock_post):
        mock_post.return_value = MagicMock(status_code=401, text="Unauthorized")
        with self.assertRaises(webex.WebexError):
            webex.send_message("hello", token="BAD", room_id="ROOM")


class CliTests(unittest.TestCase):
    @patch("ipmapper.api.lookup_many", return_value=([RECORD], []))
    def test_cli_lookup_returns_zero(self, _):
        with patch("sys.stdout", new=io.StringIO()):
            self.assertEqual(cli.main(["8.8.8.8", "--json"]), 0)

    @patch("ipmapper.api.lookup_many", return_value=([], ["bad"]))
    def test_cli_returns_one_when_nothing_found(self, _):
        with patch("sys.stdout", new=io.StringIO()):
            self.assertEqual(cli.main(["nope"]), 1)


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()

    @patch("ipmapper.api.lookup_many", return_value=([RECORD], []))
    def test_post_lookup_renders_table(self, _):
        page = self.client.post("/", data={"ips": "8.8.8.8"})
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Mountain View", page.data)

    @patch("ipmapper.api.lookup", return_value=RECORD)
    def test_json_endpoint(self, _):
        resp = self.client.get("/api/lookup/8.8.8.8")
        self.assertEqual(resp.get_json()["country"], "United States")

    def test_json_endpoint_rejects_private_ip(self):
        resp = self.client.get("/api/lookup/192.168.1.1")
        self.assertEqual(resp.status_code, 400)
        self.assertTrue(resp.get_json()["error"])


if __name__ == "__main__":
    unittest.main()
