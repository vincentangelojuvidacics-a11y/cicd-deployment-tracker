# GitHub-Triggered CI/CD Deployment Tracker

A Python application that watches every commit pushed to this GitHub repository.
A **GitHub webhook** starts a **Jenkins** pipeline that lints the code, runs the
**Python unit tests**, and deploys commits on `main`. The Python **tracker** then
records the build and posts its **success or failure** to a **Webex Teams** space,
with the commit, author, test counts, failed tests and a link to the build.

The codebase under test is a small REST API app, the **IP Geolocation Mapper**
(`ipmapper/`), so the pipeline has real Python code and real tests to work on.

Built by **Runtime Rebels (Group 2)** for IT26210 – System Integration and
Architecture (DEVASC), University of Santo Tomas CICS, section 4ITD.
Topic 5: GitHub-Triggered CI/CD Deployment Tracker.

| Member | Agile role | Main work |
| --- | --- | --- |
| Myles Reyes | Scrum Leader | Sprints and backlog, unit tests and first Jenkins pipeline (#3), review and merge of #14, #15 and #16 |
| Angelo Juvida | Recorder | Project setup (#1), meeting records, README (#6), documentation |
| Richard Aaron Almonte | Developer / CI-CD | Sample REST API app (#2), deployment tracker and Deploy stage (#4), contributing guide (#5), clearer rate-limit errors (#12) |
| Jzranil Ykoev Navarro | QA | Code review, failing-build demo |

## How it works

```
Developer ──git push──► GitHub ──webhook──► Jenkins
                                              │
          Checkout → Set up Python → Lint (flake8) → Unit Tests (pytest) → Deploy (main only)
                                              │
                                              ▼
                     python -m tracker notify  (always runs, pass or fail)
                       ├─ reads Jenkins variables + git log  → commit, author, branch
                       ├─ reads test-results/junit.xml        → passed / failed tests
                       ├─ appends to build-history.json       → build and deployment history
                       └─ HTTPS POST webexapis.com/v1/messages → status card in Webex
```

| Module | Purpose |
| --- | --- |
| `tracker/build_info.py` | Commit and build details from Jenkins variables and `git log` |
| `tracker/junit.py` | Parses the JUnit XML report (totals, failures, failed test names) |
| `tracker/notifier.py` | Builds the Webex Markdown message and sends it |
| `tracker/history.py` | JSON history of builds and deployments |
| `tracker/__main__.py` | CLI: `notify` and `history` |
| `ipmapper/` | Codebase under test: ipify + ipapi.co REST client, CLI, Flask map, Webex client |
| `tests/` | Unit tests for both packages; every HTTP, Git and Webex call is mocked |
| `Jenkinsfile` | The pipeline as code |

## Requirements

- Python 3.10 or later, Git
- Jenkins (for example in Docker) with the Git, GitHub and JUnit plugins
- A Webex bot token and the ID of a room the bot belongs to

## Install

```bash
git clone https://github.com/vincentangelojuvidacics-a11y/cicd-deployment-tracker.git
cd cicd-deployment-tracker
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements-dev.txt
```

## Tracker usage

```bash
# What Jenkins runs after every build (also works locally)
python -m tracker notify --status SUCCESS --junit test-results/junit.xml --deployed
python -m tracker notify --status FAILURE --stage Lint
python -m tracker notify --status SUCCESS --dry-run     # print the message, do not send

# Show the recent builds and the last deployment
python -m tracker history --limit 10
```

If Jenkins reports SUCCESS but the JUnit report contains failures, the tracker
reports FAILURE. If Webex cannot be reached, the build is still recorded and
the error is printed; it never hides the real build result.

### Webex setup

```bash
export WEBEX_TOKEN="your-bot-token"
export WEBEX_ROOM_ID="your-room-id"
export TRACKER_HISTORY="build-history.json"   # optional
```

Never commit tokens. `.env` is in `.gitignore`; see `.env.example`.
In Jenkins the token and room ID are **Secret text** credentials.

## CI/CD with Jenkins

1. Run Jenkins: `docker run -d -p 8080:8080 --name jenkins jenkins/jenkins:lts`
   (install `python3`, `python3-venv` and `git` inside the container).
2. Install the Git, GitHub and JUnit plugins.
3. Add **Secret text** credentials `webex-token` and `webex-room-id`.
4. Create a **Pipeline** job, "Pipeline script from SCM", pointing at this repo.
5. Add a GitHub webhook to `http://<jenkins-host>:8080/github-webhook/`
   (use ngrok if Jenkins is on a private network; the Jenkinsfile also polls GitHub every minute).

Every push runs Checkout → Set up Python → Lint → Unit Tests → Deploy (main only),
then the tracker posts the result to Webex.

## Testing

```bash
flake8
python -m pytest
```

## The codebase under test (ipmapper)

```bash
python -m ipmapper 8.8.8.8 1.1.1.1     # geolocate addresses in a colored table
python -m ipmapper --web               # Flask dashboard with a map
```

## Limitations

- One repository and one Jenkins job; no multi-repo dashboard yet.
- "Deploy" copies the app to a folder on the Jenkins server and smoke-tests it;
  there is no staging or production server.
- The history file lives on the Jenkins server; there is no database or web view yet.
- The webhook needs Jenkins to be reachable from GitHub (ngrok or polling otherwise).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for the branching strategy and review process.
