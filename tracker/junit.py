"""Reads the JUnit XML report that pytest writes in the Unit Tests stage."""

import os
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field


@dataclass
class TestSummary:
    total: int = 0
    failures: int = 0
    errors: int = 0
    skipped: int = 0
    seconds: float = 0.0
    failed_tests: list = field(default_factory=list)
    found: bool = True

    @property
    def passed(self):
        return self.total - self.failures - self.errors - self.skipped

    @property
    def ok(self):
        return self.found and self.failures == 0 and self.errors == 0


def parse_junit(path):
    """Summarize a JUnit report. A missing report means the tests did not run."""
    if not os.path.exists(path):
        return TestSummary(found=False)
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError:
        return TestSummary(found=False)

    suites = [root] if root.tag == "testsuite" else root.findall("testsuite")
    summary = TestSummary()
    for suite in suites:
        summary.total += int(suite.get("tests", 0))
        summary.failures += int(suite.get("failures", 0))
        summary.errors += int(suite.get("errors", 0))
        summary.skipped += int(suite.get("skipped", 0))
        summary.seconds += float(suite.get("time", 0) or 0)
        for case in suite.iter("testcase"):
            if case.find("failure") is not None or case.find("error") is not None:
                summary.failed_tests.append(f"{case.get('classname')}.{case.get('name')}")
    return summary
