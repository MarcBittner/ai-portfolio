# prior-auth-change-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://prior-auth-change-gate-demo.tanglement.dev

![change gate screen](docs/screenshot.png)

A health plan's engineers use AI coding tools on the code that decides prior authorization and reports diagnosis codes. A change can look right and still deny care to a member who qualifies. This demo sorts each change by what it can harm, runs the checks that must pass before it merges, and shows what that policy costs in review hours. All members, code and history are invented.

## Try it

1. Click **PA-412 Simplify the six-week therapy rule** and press **Run required checks**. It is blocked: member M-1001, at exactly six weeks, goes from approve to deny, and the denial rate rises from 38.4% to 43.5%.
2. Click **PA-420 Log the full request to help debugging** and press **Run required checks**. It is blocked because the log now holds the member ID, name and date of birth.
3. Click **PA-421 Tidy up the decision rule** and press **Run required checks**. It passes, and no answer changes.
4. Under **Is the review policy worth its hours?**, untick **Golden cases on decision and code changes**. Watch **Defects escaped** rise in the **Your policy** row and the decision note change.
5. Set **Person reviews changes over** to **0**. Review hours go up.

## Why it is built this way

- The review level follows what a change can harm (care, risk codes, member data), not its size. A one-character change to a threshold can deny care.
- Checks run the real old and new functions against hand-checked answers. A change that reads well is not evidence.
- The code lookup is checked across many requests in one process, because a cache fault only shows on the second model year.
- The policy is replayed over past changes, with its assumptions on screen, so the team can argue with the numbers and not with each other.

## Technical details

- Python 3.11 and FastAPI. One static page with no build step. No database and no stored state.
- `src/authgate/logic.py` holds each current function and its proposed replacement. The diff on screen is taken from that source.
- The release-day forecast runs both versions over 2,000 seeded sample requests.
- The replay uses 120 seeded changes. How often a check or a person finds a defect is an assumption, not a measurement.
- Tests: pytest covers the golden cases, which changes are blocked, the log scan and the replay totals. CI runs them with ruff.
- Not included: a connection to a real repository or coding tool, sign-in, and real clinical policy. The therapy and code rules are simplified examples.

```sh
docker build -t prior-auth-change-gate . && docker run -p 8080:8080 prior-auth-change-gate
```
