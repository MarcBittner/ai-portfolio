# Endpoint alert triage desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://endpoint-alert-triage-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A security engineer on call gets a pile of laptop alerts and has to decide which ones matter.
This app scores the alerts, groups them into cases, ranks them, and asks a person to approve
before a simulated containment step runs.

**Live demo: [endpoint-alert-triage-desk.demo.tanglement.ai](https://endpoint-alert-triage-desk.demo.tanglement.ai)**

The laptops, people, alerts and answer key are invented.

![The case queue with the signals behind the top case](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/endpoint-alert-triage-desk/docs/main.webp)

## Try it

1. The page opens on the top case. Read the signal table, then press **Explain**. You see a short note, who worded it, and a three-line playbook.
2. Press **Simulate a wrong model note**. The note claims a count that is not in the case, so the template text is shown instead.
3. Press **Propose containment**, then **Apply without approval**. It is refused. Press **Approve**, then **Apply**. The step is recorded as simulated.
4. Open **Device policy**, pick "Block unsigned programs in Downloads (breaks engineers)" from **Load a sample policy...**, press **Check (dry run)**, then **Roll out**. The canary ring passes, the early ring breaks 33% of its devices, and the rollout is rolled back.
5. Open the **Eval** tab to see the scorer against a rule that trusts the vendor's severity.

## Screens

| Screen | What it does |
|---|---|
| Case queue | Ranked cases, the weighted signals for each, the note and the containment buttons |
| Device policy | Draft a device rule as JSON, count what it would hit, roll it out in rings |
| Eval | Scores on six seeded fleets, with the scenario the scorer misses |
| Audit and ops | Audit log, counters, gateway status and **Reset session** |

## How the AI is kept honest

- **Code sets the verdict.** A fixed table of signal weights scores each alert: signature, parent process, sensitive target, sign-in events and change tickets among them. The model writes a note afterwards. The table was written by the same author as the test data.
- **A number check screens the note.** It reads each run of digits, with any decimal part, and shows the template if one is not in the case facts. A number spelled as a word passes, and so does a wrong claim that reuses a number from the facts.
- **Containment waits for an approval.** Apply is refused until the proposal is approved, and isolating needs a contain verdict. There is no sign-in, so whoever opens the page can approve.
- **A rollout must list the canary ring first.** The guard also refuses a block-mode rule on unsigned programs that hits over 20% of devices in scope. A ring with more than 10% broken halts the run. A rule that only requires encryption or a current sensor counts no device as broken. A narrow scope can leave the canary ring empty, and an empty ring passes.

![A rollout halted at the early ring and rolled back](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/endpoint-alert-triage-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  F[Seeded fleet and alerts] --> T[Scoring and grouping]
  A --> T
  A --> C[Containment proposals]
  A --> P[Policy checks and rollout]
  T -->|facts| M[Model endpoint, optional]
  P -->|request text| M
  C --> L[Audit log in memory]
  P --> L
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Screen | One static HTML page |
| Storage | Python memory, no database |
| AI | An optional model server, set with `LLM_GATEWAY_URL` |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/endpoint-alert-triage-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m eptriage.evaluate
uvicorn eptriage.api:app --port 8080
```

Open http://localhost:8080. Set `LLM_GATEWAY_URL` to the base address of a server that answers `/v1/chat/completions` without a key or a model name.

## Technical details

- **Privacy:** proposals, the audit log and isolated devices are kept in memory and shared by visitors. With a model set, a note request sends the case facts, including the invented device and owner ids. A model-drafted policy sends the text you typed. Both send a caller address in a header, which the caller can forge.
- **Verdicts:** a score of 6 or more is contain, 3 to 5 investigate, 0 to 2 needs info, below 0 close. Alerts of one owner no more than 90 minutes apart join one case, which takes its highest score.
- **Containment:** proposals are refused for close and needs info cases. Three devices can be isolated at once. Applying changes a list in memory and touches no real device or account.
- **Eval:** on fleets 1 to 6 the scorer escalates 36 of 42 attack cases and 0 of 132 benign ones. The vendor-severity rule reaches the same recall and escalates 84 benign cases. All six misses are a credential dump through a signed program, left as needs info.
- **Data:** the demo fleet uses seed 7: 48 laptops and 30 alerts in 29 cases.
- **Model failures:** with no endpoint set, or a refused connection, the template is shown. A mistyped address, an oddly shaped reply or a policy with no name can cause a server error.
- **Not included:** real detection, identity or device management products.
