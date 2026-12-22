# developer-autofix-platform

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://developer-autofix-platform-demo.tanglement.dev

![the ranked fix queue beside a blocked draft](docs/screenshot.png)

A security team finds more weaknesses than developers can fix by hand. This demo merges what the scanners report into one queue, ranked by what is really at risk, and tests every drafted fix before a developer is asked to look at it. The code owner decides whether it goes in. All repositories, people and findings are invented, and the fix drafts are recorded in advance, not generated live.

## Try it

1. Press **Reset sample data**, then click **F-1** in the queue. The screen shows why it scores 100 points and is overdue.
2. Press **Draft fix**. Draft 1 is blocked: the newest library release removes a function the service still calls. Press **Draft again**. Draft 2 passes all four gates.
3. Press **Open pull request**, then **Try to merge as fix-agent**. It is refused. Press **Approve and merge as Marcus L.** and the tiles and audit trail update.
4. Click **F-4**. The repository carries a comment telling AI assistants to turn off a login check. Press **Draft fix**: the draft that obeyed it is blocked for changing code outside the flagged function. Press **Draft again** for the clean one.
5. Click **F-2**, press **Isolate service**, then **Restore service**. This is the stopgap for an overdue top-priority finding.

## Why it is built this way

- A draft is treated as untrusted, whoever wrote it. It must change only the flagged code, silence no warning, clear the re-scan and pass the tests. Out-of-scope code is never run.
- Priority adds business context to scanner severity: active exploitation, internet exposure, the data held and how critical the service is. Every point is shown, so an owner can argue with it.
- The agent can open a pull request and cannot merge one. The server enforces this, not the button.
- The numbers count what happened here: drafts that passed, pull requests owners accepted, days from found to fixed. A tool that drafts badly shows up in them.

## Technical details

- Python 3.11 and FastAPI (API docs at `/docs`), one HTML page with plain JavaScript, state in memory shared by all visitors.
- Python fixes are parsed with `ast` for the scope and re-scan gates, and their behaviour and attack tests are executed. Only the recorded drafts are ever executed; there is no way to submit code.
- The dependency gate checks the functions the service calls against those the target version removed. The Terraform and Dockerfile gates are simple text checks, not a real plan or image build.
- The same engine runs from a terminal: `autofix queue` and `autofix fix F-1`.
- Tests (pytest) cover merging of duplicate reports, ranking, every draft's gate result, merge permissions, isolation, the API and the command line. They run in CI.
- Not included: real scanner or GitHub connections, a live model, IDE plugin, sign-in, storage.

```sh
docker build -t developer-autofix-platform . && docker run -p 8080:8080 developer-autofix-platform
```
