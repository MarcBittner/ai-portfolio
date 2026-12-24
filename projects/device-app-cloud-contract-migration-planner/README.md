# Release Planner for a Shared Data Format Change

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://device-app-cloud-contract-migration-planner.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A connected exercise machine, its phone app and its online services all read the same
workout file, and each updates on its own schedule. This app takes a release plan for a
new file format and shows which sessions would fail, in which week, and why.

**Live demo: [device-app-cloud-contract-migration-planner.demo.tanglement.ai](https://device-app-cloud-contract-migration-planner.demo.tanglement.ai)**

The product, its versions, the adoption rates and the session counts are invented.

![A release plan with its verdict and failures by root cause](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/device-app-cloud-contract-migration-planner/docs/main.webp)

## Try it

Here v1 is the old format and v2 the new one.

1. Press **Big-bang cutover**. The plan is blocked, with a cloud cause and a local pairing cause.
2. Tick **cloud adapter**, set **Cloud drops v1** to week 20 and press **Simulate**. `cloud_serves_v2_to_v1_reader` goes. `local_pairing_v2_writer_v1_reader` stays, and a few late failures appear as `cloud_contracted_v1`.
3. Set **Firmware floor** and **App forced upgrade** to week 2, set the drop to week 5 and press **Simulate**. Local pairing failures shrink, and dropping v1 early now costs more.
4. Press **Show the safe plan**. The fields fill with an approved plan.

## What it does

| Part | What happens there |
|---|---|
| The plan | Set the weeks for new writers, dropping v1 and forced upgrades, and whether an adapter runs |
| Verdict | Approved or blocked, the peak failure share and the blocking lines |
| Failures grouped by root cause | Failed sessions per cause, added over 20 weeks |
| Week by week | Version shares and the failure share for each week |

Firmware 3.1 and app 7.1 read both formats. Firmware 3.2 and app 7.2 also write v2. The adapter lets the cloud keep serving v1 to old clients.

## Why it is built this way

- **The same plan gives the same answer.** Adoption is worked out as expected shares, with no random draws. The limit: the rates are assumed, not measured.
- **The adapter does not fix the direct link.** The local pairing cause has no adapter term. The limit: it assumes any machine version can meet any app version, in proportion to their shares.
- **A week blocks the plan when its failure share, rounded to two decimals, is above 1%.** The limit: with no adapter, an approved plan can still list a blocking line about the missing adapter.
- **The safe plan comes from a narrow search.** It keeps the adapter on, puts both forced upgrades in the same week from 1 to 6, and ships writers one to four weeks later. Of those it approves, it takes the earliest v1 drop. The limit: other plans are not tried.
- **Causes are counted separately.** The limit: the weekly share adds them and stops at 100%, so a session that two causes would hit counts twice.

![The same planner after the safe plan is chosen](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/device-app-cloud-contract-migration-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> S[Weekly adoption and failure model]
  A --> P[Safe plan search]
  P --> S
  S --> V[Verdict, causes and weeks]
  V --> B
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 |
| Server | FastAPI, Uvicorn, Pydantic |
| Page | One static HTML file with its own script |
| Model | None |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. No keys.

```bash
cd projects/device-app-cloud-contract-migration-planner
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn dacm.api:app --port 8080
```

Then open port 8080.

## Technical details

- **Adoption:** each week 22% of the firmware on older versions moves to the newest release, and 15% for the app. A forced week moves 88% of firmware 3.0, or 95% of app 7.0.
- **Sessions:** the model assumes 100,000 sessions a week.
- **Inputs:** writer and drop weeks run from 1 to 20, forced weeks from 0 to 20, where 0 means none. The server refuses values outside these with status 422. A drop week before the writer week is moved up to it.
- **Without an adapter:** the drop week does not change the result.
- **A rough edge:** if old installs never fall under 1% within 20 weeks, a blocking line can read "week None".
- **Privacy:** the app has no database and saves no plans.
- **Not included:** real devices, users, telemetry or a language model.
