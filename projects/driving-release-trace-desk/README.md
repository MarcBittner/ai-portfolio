# Can this truck software release be frozen?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://driving-release-trace-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A quality team has to show that a release of automated truck software is complete before freezing it:
requirements lead to design, code and tests, changes are followed through, and problems are dealt with.
This app runs those checks on a small set of records and says what blocks the release.

**Live demo: [driving-release-trace-desk-demo.tanglement.dev](https://driving-release-trace-desk-demo.tanglement.dev)**

The vehicles, records and people are invented. It is not a safety assessment.

![A blocked release with its findings](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/driving-release-trace-desk/docs/main.webp)

## Try it

1. Open the page. Highway braking 4.2 reads "Blocked, 7 open findings".
2. In the traceability table, select SWR-20. You see what it traces up and down to, and that SYS-20 above it is at revision 2.
3. Under **Findings**, press "Update SWR-20 and confirm the link". Fill in **Root cause** and **Corrective action**, then press **Close and verify**. Its design and test case now show as new findings.
4. Press **Lane keeping 2.7.1**, which reads "Ready to baseline". Under **Change impact**, choose SYS-60 and press **Raise change**. The release is blocked and the impacted records are listed.
5. Press **Build audit evidence packet**, then **Reset records** to start that release again.

## What it does

| Part | What it does |
|---|---|
| Findings | Lists what blocks the release, with a process area and a way to close it |
| Traceability, product requirement to release evidence | One row per software requirement, from product need to test and anomaly |
| Change impact | On the page, raises a system requirement revision and lists the records below it |
| Closed findings | Shows the cause, the action and whether the check passed on closing |
| Build audit evidence packet | Writes measures, the trace table, findings and changes as text |

## Why it is built this way

- **A link remembers the revision it was checked against.** When the upper record moves on, the record directly below is flagged. Limit: records further down are flagged only as each one above them is updated.
- **A fix needs a cause and an action.** The server refuses a fix that leaves either blank, and runs the checks again. Limit: the fix is recorded as done on the invented record; no test or code is run, and one fix can clear a second finding that gets no note.
- **A baseline ID needs no open findings.** It is made from the build and each record's ID and revision. Limit: it does not cover review names, test results or links.
- **The checks are plain rules.** The same records and actions give the same findings. Limit: they cover a few gap types, not a whole process standard.
- **The server keeps no visitor records.** The page sends your actions and they are replayed on a copy. Limit: reloading the page loses them, and a request takes 60 actions at most.

![Impact of a raised change](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/driving-release-trace-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page with your actions] --> A[FastAPI app]
  D[Invented records] --> C[Copy and replay]
  A --> C
  C --> R[Trace and checks]
  R --> B
  R --> P[Evidence packet]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Uvicorn, Pydantic |
| Checks | Plain Python over records held in code |
| Page | One HTML file with an inline script |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/driving-release-trace-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn tracedesk.api:app --port 8080
```

## Technical details

- **Checks:** missing downward links, untested software requirements, failed or old test results, open anomalies, missing reviews and ASIL C or D self-review of system, software, design and code records, and unconfirmed changes.
- **Process areas:** findings name Automotive SPICE areas as a guide only.
- **Releases:** two, with different records; one starts with planted gaps.
- **API:** the page calls `/api/releases`, `/api/review` and `/api/packet`.
- **Privacy:** there is no sign-in. The text you type is sent to the server and returned, not stored by the app.
- **Tests:** they cover the planted gaps, tracing both ways, change impact, the baseline and the API.
- **Not included:** no import from requirement or test tools and no signatures.
