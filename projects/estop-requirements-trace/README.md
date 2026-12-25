# Wireless emergency stop: requirements traced to tests

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://estop-requirements-trace-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

People work next to machines that drive themselves or are driven from far away, so the emergency
stop has to be specified fully before anyone builds it. This app lists the requirements for a
wireless stop button, shows which are proven by a test, and shows what a proposed change breaks.

**Live demo: [estop-requirements-trace-demo.tanglement.dev](https://estop-requirements-trace-demo.tanglement.dev)**

The requirements are invented and the hardware is simulated in software. This is not a certified safety system.

![The requirements table with 7 of 10 verified and the missing requirements listed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/estop-requirements-trace/docs/main.webp)

## Try it

1. Read **Traceability and coverage**. The page says 7 of 10 requirements are verified by a passing test, and that the remote control feature has no unhappy, safety or security requirement.
2. Under **Impact analysis**, leave **Heartbeat ms** at 250 and press **Analyse change**. The worst-case stop after link loss goes from 430 to 1030 ms, and test TC-02 fails.
3. Under **Trade study**, press **Compare options**. It recommends a 50 ms heartbeat with a stop after 6 missed frames, above a table of the options.
4. Under **Check a draft requirement**, press **Check** on the sample sentence. Three findings appear: no "shall", the word "fast" has no pass or fail line, and no measurable limit.

## What it does

| Part | What it does |
|---|---|
| Traceability and coverage | Ten requirements with type, domains, test and status, wording problems under the text, and a CSV download |
| Impact analysis | Takes changed settings and lists the affected requirements' tests, their results, the domains to review and the new worst-case stop time |
| Trade study | Compares 20 heartbeat and missed-frame settings by stop time, false stops per hour and radio frames |
| Check a draft requirement | Runs the wording rules on a sentence you type |

## Why it is built this way

- **A requirement is verified only when its linked tests pass.** The status is worked out from a test run, not typed in. Limit: the tests drive a software receiver, and the 100 ms output test reads a set delay of 30 ms instead of measuring one.
- **A change is tried on the changed design.** The same test cases run with your settings on the software receiver. Limit: the page changes five settings only, and a change that passes is not shown to be safe. A battery warning level of 20 percent passes too.
- **The simulated receiver starts stopped and holds a stop.** Only an accepted reset frame starts it, and a reset is ignored while the button is held. Frames with a wrong code or an old sequence number are rejected. Limit: these rules use a demo key written in the code, and two of them can be switched off in the impact analysis.
- **The draft check is plain rules.** The same sentence gets the same findings. Limit: it uses word lists, so "The machine shall halt when bad" gets no finding.

![The impact analysis showing a failed link loss test after a slower heartbeat](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/estop-requirements-trace/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  R[Requirements in code] --> M[Trace matrix and impact]
  A --> M
  M --> T[Test cases] --> S[Simulated receiver]
  A --> C[Trade study]
  A --> L[Wording rules]
  R --> L
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Page | one static HTML file with an inline script |
| Data | requirements written in code, no database |
| Tests | pytest |

No AI model is called.

## Run it

Needs Python 3.11 or newer. Run these from this project's folder.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn reqtrace.api:app --app-dir src --port 8080
```

## Technical details

- **Privacy:** no accounts and no cookies. The app keeps nothing you type: each request is worked out and returned.
- **Link loss:** the receiver stops after 4 missed heartbeats of 100 ms. With the 30 ms delay, the worst case is 430 ms against a limit of 500.
- **Input ranges:** heartbeat 10 to 2000 ms, missed frames 1 to 20, battery level 0 to 50 percent. Numbers outside these ranges are refused and the page asks you to check them. An emptied box is sent as 0. The link loss test stops counting after 10 seconds.
- **False stops:** the trade study assumes frames are lost independently. Real radio loss comes in bursts and needs field data.
- **Recommendation:** among options within the stop budget, those with at most one false stop per 100 hours come first, then the fewest frames. If none is that quiet, the fewest false stops wins.
- **Tests:** they cover the coverage gaps, broken designs, the exact link-loss timeout, the recommendation, the wording rules and the API.
- **Not included:** a requirements management tool, real radio or hardware, and sign in.
