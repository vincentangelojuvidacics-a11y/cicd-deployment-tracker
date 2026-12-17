# Contributing (Runtime Rebels workflow)

## Branching strategy (GitHub Flow)

- `main` always passes the Jenkins build. Nobody pushes to it directly.
- Each backlog item gets its own branch, named after its type and issue number:
  - `feature/12-web-dashboard`
  - `fix/18-tracker-lint-failure`
  - `test/21-webex-tests`
  - `docs/25-readme`
- Open a pull request into `main` when the work is done.

## Pull requests and code review

1. Run `flake8` and `python -m pytest` locally before pushing.
2. Open a PR that links its issue (`Closes #12`) and says how you tested it.
3. QA (Jzranil Ykoev Navarro) reviews PRs and checks the Jenkins result and the
   tracker's Webex message. Another member reviews any PR that QA writes, so
   nobody approves their own work.
4. Merge with "Squash and merge" only after an approval and a green build.

## Merge conflicts

1. `git checkout main && git pull`
2. `git checkout <your-branch> && git merge main`
3. Fix the files Git marks, keeping both sides' intended changes.
4. Run the tests again, then commit and push. Ask the author of the other
   change if you are unsure which version is correct.

## Commit messages

Use the imperative mood and the issue number: `Report failed stage in Webex (#18)`.

## Sprint summary and backlog

- **Sprint 1:** project structure and dependencies (#1, Angelo) and the sample
  REST API app the pipeline tests (#2, reassigned to Richard, PR #10).
- **Sprint 2:** unit tests with mocks and the first Jenkins pipeline (#3,
  reassigned to Myles, PR #11).
- **Sprint 3:** README (#6, Angelo, PR #13), the CI/CD deployment tracker with
  Webex status and a Deploy stage (#4, Richard, PR #14), this contributing
  guide (#5) and clearer rate-limit errors (#12, taken over by Richard to meet
  the deadline, PR #15).
- **Still in the backlog:** Jenkins result as a GitHub status check (#7), a web
  dashboard of build history (#8) and a Webex bot for `/status` and
  `/last-deploy` (#9).
