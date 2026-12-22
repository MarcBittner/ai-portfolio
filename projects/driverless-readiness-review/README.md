# driverless-readiness-review

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://driverless-readiness-review-demo.tanglement.dev

![test results for each scenario in simulation, closed course and on road](docs/screenshot.png)

Before a new software build drives a car with no one in it, someone has to say which road conditions it can handle. The test results often disagree: simulation passes while the test track fails. This app finds out why, records what gets reported, ranks the risks and shows which conditions stay in the operating design domain (ODD). All data is invented.

## Try it

1. Press **Investigate S01**. The cause says the simulation setup is wrong. Open **Query and rows** under question 4: simulation assumed 80 ms of actuation latency and the vehicle measures 150 ms.
2. Leave **Outcome** on **pass**, type a **Reason** of at least 15 characters and press **Record outcome**. The app refuses and says why.
3. Change **Outcome** to **fail** and press **Record outcome**. It says **Recorded.**
4. Open **2. Risks**. S01 is first. Under **Mitigation** pick **Remove this condition from the operating domain** and press **Save mitigation**.
5. Open **3. ODD and readout**. Unprotected left turn now says **Restrict**. Press **Write leadership readout**. The line under it says who wrote it and what was checked.

**Reset demo data** puts everything back. Visitors share the data.

## Why it is built this way

- Test setup is ruled out before software is blamed: build, map, pass rule and latency, with sample size shown beside them. Averaging a wrong simulation with a track result hides the failure.
- Each finding shows its SQL and rows, so a reviewer can check it instead of trusting it.
- The server refuses a pass that the evidence or the test plan does not support. A missing run is never counted as a pass.
- A language model writes the leadership note and code checks it: every top risk named, no new numbers, no claim that the build is safe. If the check fails or no model answers, a fixed template is used.

## Technical details

- Python 3.11, FastAPI (`/docs`), SQLite through the standard library with parameterised SQL.
- One static page in plain JavaScript. No build step.
- The database is rebuilt from invented data on every start.
- Tests (pytest): investigation causes, scope gaps and regressions, refused outcomes, risk order, ODD status and the readout checks.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Not included: sign-in, import of real test logs, simulation itself.

```sh
docker build -t driverless-readiness-review . && docker run -p 127.0.0.1:8080:8080 driverless-readiness-review
```
