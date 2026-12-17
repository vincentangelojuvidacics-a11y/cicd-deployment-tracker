"""GitHub-Triggered CI/CD Deployment Tracker (Runtime Rebels, IT26210 DEVASC).

Runs inside the Jenkins pipeline after every GitHub push. It collects the
commit and build details, reads the JUnit test report, records each build
and deployment in a history file, and posts the result to a Webex Teams space.
"""

__version__ = "1.0.0"
