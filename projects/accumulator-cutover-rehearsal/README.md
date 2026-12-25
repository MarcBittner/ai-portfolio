# Can deductible balances move to a new service without a wrong answer?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://accumulator-cutover-rehearsal-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A health plan keeps what each member has paid toward the deductible in an old service, and clinics ask it all day.
It must be replaced while running.
The app plays the cutover plan against both services, counts the wrong answers, and writes the runbook once the plan holds.

**Live demo: [accumulator-cutover-rehearsal-demo.tanglement.dev](https://accumulator-cutover-rehearsal-demo.tanglement.dev)**

The health plan, its members and the claims are invented.

![The first plan: 1,202 wrong answers, day by day, next to the steps that cause them](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/accumulator-cutover-rehearsal/docs/screenshot.png)

## Try it

1. Open the page. The plan makes 1,202 of 2,523 answers wrong. Open **Members** and press one to see which claims the new service has wrong.
2. Press **Recognise a claim by number and version**. Corrections now replace the claim, and 262 wrong answers remain.
3. Press **Write to both before the copy starts**. No answer is wrong, yet the plan is held: the comparison has met no corrected claim and no pharmacy file sent twice.
4. Press **Compare until Wed 18 Nov**. The plan can run. It names 70 members whose balance will change, because the old service had it wrong. Press **Read the runbook**.
5. Break it: set **Go back to the old service** to Fri 27 Nov. The old service stopped getting claims two days before, so 33 answers are wrong. **Reset sample data** starts over.

## Screens

| Screen | What it does |
|---|---|
| The plan | The day of each step, the copy settings, and two ways to break it |
| What goes wrong | Wrong answers by cause, the move's own faults apart from the old ones |
| Members | One family's claims with what each service said, and who sees a new balance |
| Runbook | Each step with its date, its check and its way back |
| Your own claims | The same rehearsal on your CSV |

## Why it is built this way

- **Both services really run.** The old one overwrites one line of text for each family. The new one keeps a row for each claim. Both are SQLite tables fed identical messages. As small stand-ins they say nothing about speed or load.
- **The old service is not the measure.** Two services that agree can both be wrong. Each answer is checked against the newest version of every claim, added up by separate code. All three share the limit rule, so a mistake there would not show.
- **A fix is tried before it is offered.** When answers are wrong, the app plays the changed plan on the same claims and offers the change only if fewer are wrong. It may miss a better one.
- **Zero wrong answers is not enough.** A plan with a known hole is held even when no claim fell into it. Example: the copy starts Saturday, double writing on Sunday, and no claim comes between. Six such holes are checked, no others. The plan also waits until each kind of message in the claims played has arrived while both services were compared.
- **The copy can die and start again.** With a key on number and version, a repeated row changes nothing. Without a key, the same crash takes the plan from 287 wrong answers to 840.

![After the guided path: one member whose old balance is wrong, and the new one agrees with the claims](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/accumulator-cutover-rehearsal/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, plan and claims kept in the browser] --> A[FastAPI]
  A --> P[Player: claims and lookups in order of time]
  P --> O[(Old service: one text row per family)]
  P --> N[(New service: one row per claim)]
  O -->|copy job| N
  P --> T[Reference: newest version of each claim]
  O --> C[Each answer compared, with its cause]
  N --> C
  T --> C
  C --> V[Verdict, tried fix, runbook]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11, FastAPI, SQLite in memory |
| Page | TypeScript, React 18, Vite |
| Tests | pytest with cases worked by hand, Vitest for the page's logic |

## Run it

Needs Python 3.11 and Node 22.

```bash
pip install -e ".[dev]"
pytest -q
cd web && npm ci && npm test && npm run build && cd ..
uvicorn cutover.main:app --app-dir src --port 8080
```

## Technical details

- **State:** each request carries the whole plan, and the server keeps no visitor data. Plan and claims stay in the browser, so a restart loses nothing.
- **Balances:** amounts are whole cents. The limits are $1,500 and $6,000 for a person and twice that for a family.
- **Old faults:** the old service counts last year's claims in this year, counts a repeated pharmacy file twice, and forgets what lies above a limit. These answers are counted apart from the move's own.
- **Way back:** the old service must get claims for 5 days after everyone has moved.
- **Load:** one rehearsal runs at a time. After 20 seconds in the queue, a visitor is asked to try again.
- **Own claims:** up to 6,000 rows. A faulty row is refused with its line number.
- **Limits:** one calendar year, one plan design, four fixed weeks. No plan or family changes.
