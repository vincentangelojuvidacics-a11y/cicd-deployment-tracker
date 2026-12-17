"""Unit tests for the CI/CD deployment tracker. No Jenkins, Git or Webex needed."""

import io
import json
import os
import tempfile
import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from rich.console import Console

from ipmapper.webex import WebexError
from tracker import __main__ as cli
from tracker import build_info, history, junit, notifier

JENKINS_ENV = {
    "JOB_NAME": "ip-mapper-pipeline",
    "BUILD_NUMBER": "42",
    "BUILD_URL": "http://jenkins:8080/job/ip-mapper-pipeline/42/",
    "GIT_BRANCH": "origin/main",
    "GIT_COMMIT": "af59f1885b0eef7d222e4c99f9dcc2f888be23b2",
    "GIT_URL": "https://github.com/runtime-rebels/cicd-deployment-tracker.git",
}

PASSING_XML = """<?xml version="1.0"?>
<testsuites><testsuite name="pytest" tests="3" failures="0" errors="0" skipped="0" time="0.5">
<testcase classname="tests.test_api.A" name="test_one"/>
<testcase classname="tests.test_api.A" name="test_two"/>
<testcase classname="tests.test_api.A" name="test_three"/>
</testsuite></testsuites>"""

FAILING_XML = """<?xml version="1.0"?>
<testsuite name="pytest" tests="3" failures="1" errors="1" skipped="0" time="1.25">
<testcase classname="tests.test_api.A" name="test_one"/>
<testcase classname="tests.test_api.A" name="test_two"><failure message="boom"/></testcase>
<testcase classname="tests.test_api.B" name="test_three"><error message="oops"/></testcase>
</testsuite>"""


def fake_git(stdout="Richard Almonte\x1frichard@example.com\x1fAdd tracker (#7)", code=0):
    return MagicMock(return_value=MagicMock(returncode=code, stdout=stdout))


def write_temp(text):
    handle = tempfile.NamedTemporaryFile("w", suffix=".xml", delete=False)
    handle.write(text)
    handle.close()
    return handle.name


def sample_info():
    return build_info.from_environment(JENKINS_ENV, runner=fake_git())


class BuildInfoTests(unittest.TestCase):
    def test_reads_jenkins_variables_and_git_commit(self):
        info = sample_info()
        self.assertEqual(info.number, "42")
        self.assertEqual(info.branch, "main")
        self.assertEqual(info.author, "Richard Almonte")
        self.assertEqual(info.message, "Add tracker (#7)")
        self.assertEqual(info.short_commit, "af59f18")

    def test_commit_url_points_to_github(self):
        self.assertEqual(
            sample_info().commit_url,
            "https://github.com/runtime-rebels/cicd-deployment-tracker/commit/"
            "af59f1885b0eef7d222e4c99f9dcc2f888be23b2",
        )

    def test_ssh_clone_url_becomes_web_url(self):
        self.assertEqual(
            build_info.github_web_url("git@github.com:runtime-rebels/repo.git"),
            "https://github.com/runtime-rebels/repo",
        )

    def test_git_failure_gives_placeholders(self):
        info = build_info.from_environment(JENKINS_ENV, runner=fake_git("", code=128))
        self.assertEqual(info.author, "unknown")

    def test_defaults_outside_jenkins(self):
        info = build_info.from_environment({}, runner=fake_git())
        self.assertEqual(info.job, "local")
        self.assertEqual(info.commit_url, "")


class JUnitTests(unittest.TestCase):
    def test_passing_report(self):
        summary = junit.parse_junit(write_temp(PASSING_XML))
        self.assertTrue(summary.ok)
        self.assertEqual((summary.total, summary.passed), (3, 3))

    def test_failing_report_lists_failed_tests(self):
        summary = junit.parse_junit(write_temp(FAILING_XML))
        self.assertFalse(summary.ok)
        self.assertEqual(summary.passed, 1)
        self.assertEqual(
            summary.failed_tests,
            ["tests.test_api.A.test_two", "tests.test_api.B.test_three"],
        )

    def test_missing_report_means_tests_did_not_run(self):
        summary = junit.parse_junit("no-such-file.xml")
        self.assertFalse(summary.found)
        self.assertFalse(summary.ok)

    def test_broken_xml_is_treated_as_missing(self):
        self.assertFalse(junit.parse_junit(write_temp("<testsuite")).found)


class NotifierTests(unittest.TestCase):
    def test_success_message(self):
        tests = junit.parse_junit(write_temp(PASSING_XML))
        text = notifier.build_message(sample_info(), "SUCCESS", tests, deployed=True)
        self.assertIn("Build SUCCESS", text)
        self.assertIn("3/3 passed", text)
        self.assertIn("Richard Almonte", text)
        self.assertIn("Deployed", text)
        self.assertNotIn("Failed stage", text)

    def test_failure_message_names_stage_and_failed_tests(self):
        tests = junit.parse_junit(write_temp(FAILING_XML))
        text = notifier.build_message(sample_info(), "FAILURE", tests, failed_stage="Unit Tests")
        self.assertIn("Build FAILURE", text)
        self.assertIn("Failed stage:** Unit Tests", text)
        self.assertIn("tests.test_api.A.test_two", text)

    def test_lint_failure_says_tests_did_not_run(self):
        text = notifier.build_message(
            sample_info(), "FAILURE", junit.TestSummary(found=False), failed_stage="Lint"
        )
        self.assertIn("did not run", text)

    def test_notify_sends_message(self):
        sender = MagicMock(return_value="msg1")
        tests = junit.parse_junit(write_temp(PASSING_XML))
        self.assertEqual(notifier.notify(sample_info(), "SUCCESS", tests, sender=sender), "msg1")
        self.assertIn("Build SUCCESS", sender.call_args.args[0])


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.path = os.path.join(self.folder, "sub", "history.json")
        self.tests = junit.parse_junit(write_temp(PASSING_XML))

    def test_record_appends_and_creates_folder(self):
        when = datetime(2026, 12, 17, 8, 0, tzinfo=timezone.utc)
        history.record(sample_info(), "SUCCESS", self.tests, True, path=self.path, now=when)
        history.record(sample_info(), "FAILURE", self.tests, False, path=self.path, now=when)
        entries = history.load(self.path)
        self.assertEqual([e["status"] for e in entries], ["SUCCESS", "FAILURE"])
        self.assertEqual(entries[0]["time"], "2026-12-17T08:00:00+00:00")

    def test_last_deployment(self):
        history.record(sample_info(), "SUCCESS", self.tests, True, path=self.path)
        history.record(sample_info(), "FAILURE", self.tests, False, path=self.path)
        self.assertEqual(history.last_deployment(history.load(self.path))["status"], "SUCCESS")

    def test_corrupt_file_loads_as_empty(self):
        with open(os.path.join(self.folder, "bad.json"), "w") as handle:
            handle.write("{not json")
        self.assertEqual(history.load(os.path.join(self.folder, "bad.json")), [])


class CliTests(unittest.TestCase):
    def setUp(self):
        self.path = os.path.join(tempfile.mkdtemp(), "history.json")
        self.env = patch.dict(os.environ, {"TRACKER_HISTORY": self.path, **JENKINS_ENV})
        self.env.start()
        self.git = patch("tracker.build_info.subprocess.run", fake_git())
        self.git.start()

    def tearDown(self):
        self.git.stop()
        self.env.stop()

    @patch("tracker.notifier.send_message", return_value="msg1")
    def test_notify_posts_and_records(self, mock_send):
        code = cli.main(["notify", "--status", "SUCCESS", "--junit", write_temp(PASSING_XML)])
        self.assertEqual(code, 0)
        mock_send.assert_called_once()
        self.assertEqual(history.load(self.path)[0]["status"], "SUCCESS")

    @patch("tracker.notifier.send_message", return_value="msg1")
    def test_failed_tests_override_success_status(self, mock_send):
        cli.main(["notify", "--status", "SUCCESS", "--junit", write_temp(FAILING_XML)])
        self.assertIn("Build FAILURE", mock_send.call_args.args[0])

    @patch("tracker.notifier.send_message", side_effect=WebexError("HTTP 401"))
    def test_webex_error_returns_1_but_still_records(self, _mock_send):
        code = cli.main(["notify", "--status", "FAILURE", "--stage", "Lint"])
        self.assertEqual(code, 1)
        self.assertEqual(len(history.load(self.path)), 1)

    def test_history_table(self):
        with open(self.path, "w") as handle:
            json.dump([{
                "time": "2026-12-17T08:00:00+00:00", "build": "42", "branch": "main",
                "commit": "af59f18", "author": "Richard", "message": "x", "status": "SUCCESS",
                "tests_passed": 32, "tests_total": 32, "deployed": True,
            }], handle)
        buffer = io.StringIO()
        args = cli.build_parser().parse_args(["history"])
        cli.cmd_history(args, console=Console(file=buffer, width=200, color_system=None))
        self.assertIn("#42", buffer.getvalue())
        self.assertIn("Last deployment: build #42", buffer.getvalue())


if __name__ == "__main__":
    unittest.main()
