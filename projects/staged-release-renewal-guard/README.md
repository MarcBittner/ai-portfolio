# Release guard: should this app update go to everyone?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://staged-release-renewal-guard.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A new version of a subscription app is with one user in ten. It crashes less, but fewer people
renew. This page looks at crashes and money together and answers: everyone, wait, or stop.

**Live demo: [staged-release-renewal-guard.demo.tanglement.ai](https://staged-release-renewal-guard.demo.tanglement.ai)**

The sleep and habit app, its users and every figure are made up.

![The Android update is stopped because renewals fell](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/staged-release-renewal-guard/docs/screenshot.png)

## Try it

1. Open the page. It reads **Stop the Android update: renewals fell**. Renewals are 72.8% new against 82.1% old, although crashes and free trials look better.
2. Set **Day of rollout** to **day 3**. It reads **Wait: not enough users yet**. Press **Move one day forward** until day 6, when it turns to stop.
3. Set **Update on** to **iOS** and the day to **day 8**. It reads **Give the iOS update to everyone**.
4. Set **Update on** to **Web**. It waits and says how many more subscribers it needs.

**Tour the page in 4 steps** walks the same path, and **Reset sample data** returns to the first view.

## What it does

| Part | What it does |
|---|---|
| Your choices | Platform, day, share of users (1 in 100 to half) and the fall in renewals you accept |
| The answer | Stop, wait or everyone, with the reason and the next step |
| Four figures | Renewals, cancellations, crash-free app opens and free trials, new beside old |
| Planned work | Each piece of work, the figure it should move, and what the update did to it |
| Trust checks | Group sizes, and resends counted once |

## Why it is built this way

- **Looking every day is safe.** Each difference has an interval from a mixture sequential probability ratio test, which is built to hold across all looks.
- **Only proven harm stops.** Stop means a protected figure is sure to be worse than your limit. Everyone means all three are sure to be within it. Each guard gets a third of the error allowance for stopping.
- **A renewal counts only when it is due.** A subscriber counts two days after the renewal day, so phones that were offline have reported.
- **Each event counts once.** The intake keys events by id, so a resend changes nothing.
- **A lopsided split gives no answer.** A chi-square test compares group sizes with the share that was set, and below p 0.001 the page waits.

Measured on 2,000 made-up releases per row: 100,000 users, 10% on the new version, 14 days, 3 points accepted. "Naive" means stopping on any day when a one-sided p value is below 0.05.

| True fall in renewals | Stopped | To everyone | Still waiting | Naive stopped |
|---|---|---|---|---|
| none | 0.0% | 54.2% | 45.8% | 42.1% |
| 3 points (the limit) | 0.1% | 1.1% | 98.8% | 96.1% |
| 5 points | 8.3% | 0.0% | 91.7% | 99.9% |
| 8 points | 88.6% | 0.0% | 11.4% | 100.0% |

The price of caution: almost half of harmless updates are still waiting after 14 days, and a fall just past the limit is rarely proven.

![A small web release that has to wait for more users](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/staged-release-renewal-guard/docs/detail.png)

## Who runs it this way

- Apple's [phased release](https://developer.apple.com/help/app-store-connect/update-your-app/release-a-version-update-in-phases) spreads an update over 7 days and can be paused for up to 30 days. People can still download it by hand.
- Google Play's [staged rollouts](https://support.google.com/googleplay/android-developer/answer/6346149) reach a share of users and can be halted. Those who already have the version keep it.
- Spotify [describes](https://engineering.atspotify.com/2024/03/risk-aware-product-decisions-in-a-b-tests-with-multiple-metrics) one decision rule over success figures and guard figures, with a non-inferiority test (proof that a figure is not worse by more than a set limit) for each guard.
- The interval that stays valid when read every day is the mixture sequential probability ratio test of [Johari, Pekelis and Walsh](https://arxiv.org/abs/1512.04922). The rule here takes it from that work; Spotify's article does not cover daily looks.

A halt does not take an update back from phones that have it. It stops the spread, and a fix has to follow.

## Architecture

```mermaid
flowchart LR
  W[world.py: made-up phones] -->|HTTP POST /events| I[intake.py]
  I --> E[(SQLite events)]
  E -->|SQL in figures.py| T[(daily totals)]
  T --> R[rules.py: one decision]
  R --> P[api.py and page]
  R --> C[decide.py: exit code]
```

The pipeline runs once, when the image is built. The running page only reads daily totals.

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and plain JavaScript |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Data | SQLite |
| Tests | pytest, ruff, NumPy for the simulation |
| Container | Docker, python:3.11-slim |

## Run it

Needs Python 3.11. The second-last command takes a few minutes, once.

```bash
cd projects/staged-release-renewal-guard
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests && pytest -q
python -m releaseguard.proof
python -m releaseguard.seed
python -m releaseguard
```

Then open http://localhost:8080. In a second shell with the same environment, `python -m releaseguard.decide --release android --day 8` exits with 1 (stop). 0 means everyone, 2 wait, 64 wrong use, 66 no figures.

## Technical details

- **Privacy:** no sign-in, no cookies set by the app, nothing a visitor chooses is saved. The public app has no route that writes.
- **Limits:** the live page holds 14 days, four shares and three made-up updates. No store account is connected.
- **Data:** a fixed seed makes the users. About 3% of events arrive one or two days late and about 2% are sent twice.
- **Tests:** the rule, failures, intake, command and a smaller version of the table.
- **Assumptions:** subscriptions renew monthly, a user stays in one group, and no phone is more than two days late.
- **Left out:** which change inside an update caused a fall, segments by country or plan, and pausing the store itself.
- **Main choice:** an always-valid interval. Not taken: planned looks with alpha spending, which needs the final sample size fixed first.
- **At ten times the size:** the intake writes to a queue and the daily totals are updated as events land, not rebuilt.
- **People's data:** here there is none. Real sleep app events would be personal data, kept wherever the intake and database run.
- **Legal duties:** not checked for this demo. They must be read from the law texts before any real use.
