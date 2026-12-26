# Poker detection sign-off

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://poker-detection-sign-off-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

The head of game security at a poker site decides which cheat detection rules may freeze a
player's money. A weak rule hits honest players, and a noisy one buries the analysts. This desk
shows what the closed cases prove, and which rules fit in the team's hours.

**Live demo: [poker-detection-sign-off-demo.tanglement.dev](https://poker-detection-sign-off-demo.tanglement.dev)**

All accounts, cases and rules are invented.

![The week's advice, the team's hours and the rules waiting for sign-off](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/poker-detection-sign-off/docs/screenshot.png)

## Try it

1. Press **Reset sample data**, then **Start with Solver match**. This rule looks right in 43 of 47 cases on the first verdict. After appeals it is 36 of 47, with 11 innocent players listed below.
2. Press **Tighten thresholds**. The new thresholds come from weeks 1 to 4 and are judged on weeks 5 to 8. The rule now hits 32 cheats and none of the innocent players in the checked cases.
3. Press **Sign off: Freeze withdrawals**. It is refused: the live rules and this one need 104 case hours, and the team has 100.
4. Press **Turn off VPN login**, then **Sign off: Freeze withdrawals** again. The rule goes live and a sign-off note appears with the evidence, the step-back point and the query.
5. Change **Analysts** to 3. The advice now turns off a proven rule, because its hours protect more money elsewhere.

## What it does

| Part | What it does |
|---|---|
| Advice for this week | Names what to tighten, turn off and release, with hours and money before and after |
| Waiting for your sign-off | New or changed rules, with closed cases, proven share, hours and money |
| Live now | Rules that act on players today |
| Who this rule hits | Lists the innocent, cheating and unchecked accounts behind the numbers |
| Judge the rules on your own accounts | Takes a CSV file or pasted rows in place of the sample |

## Why it is built this way

- **Proof is counted after appeals.** A sanction that was overturned counts as an innocent player. The share shown is the low end of a 95% Wilson interval, so 8 right out of 8 proves only 74.7%. The limit: closed cases were picked by older rules and reports, so they may not represent the accounts nobody checked.
- **Thresholds are set and judged on different accounts.** The search reads the earlier half of the weeks, and the later half judges the result. The limit: you can still tune by hand against the judging weeks.
- **A sign-off can be refused.** The server works the numbers out again and refuses a level the cases do not support, or a rule that takes the team over its hours. The limit: there is no sign-in and nothing is connected to a real poker site.
- **Freezing and reviewing keep different amounts.** If a rule only opens a case, money withdrawn before an analyst opens it counts as lost. The limit: this uses one waiting time for the whole team.
- **The plan is worked out across the rules.** It tries the combinations of proven rules and takes the one that keeps the most money within the hours. An account flagged twice is one case. The limit: harm to an innocent player has no price here, only the bar you set.

![A refused sign-off with the live rules that could make room](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/poker-detection-sign-off/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, keeps the desk] -->|settings, rules, optional CSV| A[FastAPI]
  A --> C[records.py: check the rows]
  C --> D[(SQLite in memory, one per request)]
  A --> R[desk.py: proof, plan, sign-off]
  R -->|rule as SQL| D
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Rules | SQL on SQLite in memory |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/poker-detection-sign-off
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
python -m uvicorn signoff.main:app --port 8080
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the server does not store the desk. Settings, rules and your file stay in the browser and go with each request to be worked out.
- **Rules as SQL:** signals and comparisons come from a fixed list and thresholds are checked numbers, so a visitor cannot send SQL. The query on the page is the one that ran.
- **Your file:** up to 5,000 accounts and 900 KB, one row per account. A faulty row is refused with its line number.
- **Sample:** `tools/make_sample.py` writes the same accounts each time.
- **Tests:** the expected numbers in `tests/test_proof.py` were worked out by hand.
- **Not included:** a live feed from game servers, sign-in, the case files themselves, and KYC checks.
