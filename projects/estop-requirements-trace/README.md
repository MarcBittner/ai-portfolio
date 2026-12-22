# estop-requirements-trace

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

People work next to autonomous and remotely driven machines, so the emergency stop has to be specified from the happy path to the edge cases before anyone builds it. This is a small desk for that: system-level requirements for a wireless e-stop, traced to tests that run against a simulated receiver, with coverage gaps, change impact analysis, a timing trade study and checks on requirement wording.

**Live:** https://estop-requirements-trace-demo.tanglement.dev · requirements and data are made up; this is a software simulation, not a certified safety system.

## Try this (about three minutes)

1. **Coverage.** Seven requirements are verified by a passing test. The ISO 13850 button, the vague remote-control requirement and the cloud stop-event record have none, and remote control is missing its unhappy, safety and security requirements.
2. **Change impact.** Press "Analyse change" with a 250 ms heartbeat: worst-case stop after link loss goes from 430 to 1030 ms and the link-loss test fails.
3. **Trade study.** Compare heartbeat periods and missed-frame limits: stop latency against nuisance stops and radio airtime.
4. **Draft check.** "The machine should stop fast when the signal is bad" is rejected for reasons you can act on.

## Run it locally

```bash
cd projects/estop-requirements-trace
pip install -e ".[dev]"
uvicorn reqtrace.api:app --app-dir src --port 8080
pytest -q
```

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, no database. `GET /health`, `$PORT`.
- **Receiver** (`receiver.py`): power-on stopped, heartbeat watchdog, latched stop, HMAC-authenticated and sequenced frames.
- **Traceability** (`cases.py`, `analysis.py`): each test case names the requirements it verifies; status comes from running it. CSV export for a requirements tool.
- **Trade study limits:** assumes independent frame loss; real radio loss is bursty.
