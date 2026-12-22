# flight-build-release-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://flight-build-release-gate-demo.tanglement.dev

![release gate screen](docs/screenshot.png)

A team that builds radios for satellites, drones and launch vehicles has to decide whether a new software build may go on the flight hardware. This page shows each program's next build, what blocks it, and the release history. A passing test run does not count if the test bench was not set up as declared. All programs, builds and logs are invented.

## Try it

1. Press **Reset demo data**. **LEO comms payload** is **Blocked**: the bench has a debug FPGA bitstream loaded, although all 42 tests passed on it.
2. Press **Reapply declared configuration**, then **Run bench tests**. The verdict turns to **Ready**.
3. Type your name in **Release approver** and press **Promote to flight unit**. The release record shows who released what.
4. Click **UAV datalink radio**. Under **Pipeline**, the first error line of the bench log is marked with a likely cause.
5. Click **LEO comms payload**, type a **Rollback reason** and press **Roll back flight unit**. The previous version returns.

## Why it is built this way

- Test results from a bench that differs from the declared configuration are rejected, and must be rerun after the bench is fixed. Otherwise a green run can describe hardware that will never fly.
- The server enforces the gate. A disabled button is only a convenience.
- The same gate runs as a pipeline step (`python -m buildgate.cli leo-payload`) and exits 1 when blocked, so the page and the pipeline cannot disagree on the rules.
- Log diagnosis is a short list of known patterns, so every suggestion can be traced to the line that caused it.

## Technical details

- Python 3.11 and FastAPI (API docs at `/docs`), one plain HTML and JavaScript page, one Docker image.
- The declared configuration, builds and logs are in `src/buildgate/programs.json`. State is held in memory, resets on restart, and visitors share it.
- Tests (pytest, run in CI) cover the gate rules, log diagnosis, promote and rollback, the API refusals and the command-line exit code.
- Not included: real build runners or hardware, sign-in, a database. The pipeline results are seeded data.

```sh
docker build -t flight-build-release-gate . && docker run -p 8080:8080 flight-build-release-gate
```
