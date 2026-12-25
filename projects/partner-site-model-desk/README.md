# Run and improve a model inside a partner's site

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://partner-site-model-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A drug research partner wants a model run on its own site, with its scientists judging the
results. This app runs the jobs, collects the decisions and lets a new model version go live
only after it is checked on each kind of work.

**Live demo: [partner-site-model-desk.demo.tanglement.ai](https://partner-site-model-desk.demo.tanglement.ai)**

All jobs, candidates and scientists are invented.

![Jobs on the site with the ranked candidates of one job](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/partner-site-model-desk/docs/main.webp)

## Try it

1. Press **Run next job**. The results review shows that job's candidates, ranked by score.
2. Press **Fill in sample reviews**, then **Post-train candidate**. A table compares the old and new version on each engine.
3. In the Train on list, choose the cryptic pockets choice and press **Post-train candidate** again. It is blocked, because another engine got worse.
4. Choose all engines, train again, set Acting as to Partner approver and press **Promote candidate**.
5. Press **Tamper with a record**, then **Verify audit log**. The change is found. **Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| Jobs on this site | A queue of six sample jobs with a button to run the next |
| Results review | Accept or reject each ranked candidate |
| Post-training | Fits a small ranking model to the reviewed rows and compares it with the live one |
| What leaves the site | Lists a receipt per finished job, with a digest in place of results |
| Audit log | Shows the latest entries, checks the chain and can edit one record on purpose |

## How the AI is kept honest

- **A new version has to hold up on each engine.** It is blocked when agreement on held-out rows drops by more than 2 points on any of the four engines. The limit: those rows and the scientists' taste are invented.
- **A version also has to be better overall.** The sum of the changes must be above zero. The limit: a gain on one engine can hide a small loss on another.
- **Promoting needs the approver role.** A scientist who presses promote is refused. The limit: the role is picked from a list, with no sign-in.
- **An edited audit record is noticed.** Each entry carries a hash of its content and of the entry before. The limit: someone who recalculates the later hashes would pass the check.

![A blocked candidate with one engine marked worse](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/partner-site-model-desk/docs/after.webp)

The model here is a stand-in: four weights fitted by gradient descent, not a large model. The
sample history holds 240 reviewed rows, and the held-out set has 150 rows for each engine.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> D[Desk: jobs, roles, audit]
  D --> M[Ranking model]
  D --> R[Receipts with digests]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI and uvicorn |
| Model | Four weights trained in plain Python |
| Screen | One HTML page with its script inline |
| State | In memory, one copy shared by visitors |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/partner-site-model-desk
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn sitedesk.api:app --port 8080
```

Then open port 8080 on your machine.

## Technical details

- **Privacy:** there are no accounts. Visitors share one desk, so another person can run jobs or reset it.
- **Roles:** vendor support is refused results. It can still read job counts, receipts and audit entries.
- **What leaves the site:** nothing is sent. The receipts show what would be allowed out.
- **Digest:** 16 characters of a hash over candidate ids and scores.
- **Restart:** a restart or the reset button returns the sample data.
- **Not included:** real discovery engines, real partner data, graphics hardware or a network boundary.
