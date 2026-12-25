# Will the next cyber exercise run, and will the audit pass

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://exercise-platform-ops-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A company that runs live cyber attack training cannot afford to miss a scheduled exercise or to
fail its security audit (SOC 2 Type II, which looks back over a whole period). This desk shows
which exercises are at risk and why, which audit tests failed, and what finished exercises still cost.

**Live demo: [exercise-platform-ops-desk-demo.tanglement.dev](https://exercise-platform-ops-desk-demo.tanglement.dev)**

The customers, staff and numbers are invented, and the sample is dated 21 December 2026.

![Three upcoming exercises at risk, each with the reason](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/exercise-platform-ops-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. **Exercises at risk** reads 3 of 3, and each row says what is in the way.
2. Open **Releases** and press **Approve and ship**. The release is blocked: its plan opens an admin port to the internet and leaves a disk unencrypted. Press **Use the corrected plan**, then **Approve and ship** again. It ships.
3. Open **Incidents** and press **File review and close**. Open **Recovery** and press **Run restore test** for the scoring database (45 minutes, "Met") and for the range image registry (180 minutes, "Missed").
4. Open **Exercises**. EX-311 and EX-312 are ready. EX-313 is still at risk because the registry restore missed its target.
5. Open **SOC 2 controls**, press **Show tests** on the A1.3 row to see the new exception, then press **Write response**, save one, and press **Download auditor evidence (CSV)**.

## Screens

| Screen | What it does |
|---|---|
| Exercises | Upcoming exercises, ready or at risk, with the reasons |
| SOC 2 controls | Six controls, their tests, and a box to answer a failed test |
| Releases | Releases, their infrastructure plans and the approval |
| Incidents | Incidents, and the review that closes an open one |
| Recovery | Recovery targets and simulated restore tests |
| Access | Staff and contractor accounts, with fixes for weak ones |
| Cloud cost | Monthly spend, and ranges still running after their exercise |
| Leadership report | A short text summary from the same records |

## Why it is built this way

- **Control results are calculated from the records.** Releases, accounts, incidents and restore tests are the input. Limit: they are sample records, and buttons change them. **Require MFA** clears that exception at once.
- **A response does not turn an exception into a pass.** It is stored beside the failed test and goes into the evidence file while that test is listed. Limit: ten spaces are accepted as a response, and an overdue restore test leaves the file, response and all, once a new test runs.
- **The server checks the plan before a release ships.** It blocks a release approved under the author's own name, one whose tests did not pass, and one where three short rules on admin ports, encryption and data store deletion find a fault. Limit: there is no sign in. The rules read only some resource shapes, so an open port written another way ships. A name of spaces ships and is then marked as an exception.
- **A shipped release's plan cannot be replaced.** The server refuses it. Limit: **Reset sample data** or a restart brings the sample back.
- **Exercise readiness and audit tests read the same restore tests.** One slow restore can hold back an exercise and add an audit exception. Limit: a test you run takes its time from size divided by an assumed rate, not from a real restore.

![A release blocked by its plan, with the two findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/exercise-platform-ops-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> A[FastAPI app]
  A --> S[Sample records in memory]
  S --> C[Controls, readiness, spend]
  A --> P[Plan check]
  C --> R[Screens, report, CSV]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Page | static HTML, CSS and JavaScript with no build step |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these from this project's folder, then open the port named in the last line in a browser.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn exerciseops.api:app --port 8080
```

## Technical details

- **Plan check:** it reads the shape that `terraform show -json` produces. It is a short list of rules (ports 22 and 3389, encryption, data store deletion), not a full policy scanner.
- **Targets:** a restore test passes when both the restore time and the data lost are within the system's targets.
- **Timing rules:** access removal within 24 hours, incident review within 7 days, a restore test no older than 90 days.
- **Privacy:** no accounts. The data is in memory and shared by visitors, so do not type anything private.
- **API:** `/docs` lists the calls.
- **Tests:** they cover the seeded exceptions, the release gate, plan checks, restore results, responses and the CSV export.
- **Not included:** sign in, a database, and connections to a cloud, ticket system or identity provider.
