# Two Companies, One IT

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://two-companies-one-it-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

When one group of clinics buys another, IT inherits two of everything. Cancel an old tool too late and it renews for a year.
Cancel it too early and a clinic opens in the morning without phones. This app tells the head of IT which tools survive,
in what order the others go, and which notice letters are safe to send this week.

**Live demo: [two-companies-one-it-demo.tanglement.dev](https://two-companies-one-it-demo.tanglement.dev)**

Both companies, their people, tools and contracts are invented.

![This week's decisions, with the order of work below](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/two-companies-one-it/docs/screenshot.png)

## Try it

1. The first screen says "Harbor on-site directory would renew for $46,800". Its notice is due on Friday, but other tools still need it. Press **See the ways out**. Each has its own date, money and side effects.
2. Press **Use this** on the advised way, "Repoint Harbor laptop management now". The item changes to "Send notice". Press **Mark notice sent**.
3. Under **Order of work**, click the first two weeks, as if the team lost them. Two rows turn red: 14 sites would be without desk phones for 5 days, and 12 sites without the directory for 6.
4. Press **See the ways out** for the phones. One week of outside help costs $3,800 and saves both. Press **Use this** and the red is gone.
5. Under **Side by side**, click **Harbor fax server** and press **Switch it off**. It is refused: two people at one clinic still sign in before 8 a.m., and 412 patient records are missing from the archive.

## What it does

| Part | What it does |
|---|---|
| To decide in the week | Letters due, renewals about to happen, sites at risk, patient data without a signed agreement (BAA), tools on neither list |
| Order of work | A timeline of every retirement, with notice dates, contract ends and the weeks the team loses |
| Side by side | Both companies' tool for each job, the advised survivor and why. Change it and the plan follows |
| A tool | Its facts, the three-year cost of keeping either one, and the check before it is switched off |
| Use your own files | Paste or load a sign-in export and your own tool lists as CSV |
| Put it in writing | A decision memo for an executive or a HIPAA auditor |

## How the AI is kept honest

- **Rules decide, a model only words the reasons.** The order, the dates, the money and every heading of the memo come from code.
- **Each reason is checked against its own facts.** A number or date that is not in them, a missing tool name, a claim that something is approved or a known phrase against the decision means the rule's own text is used instead. The page says which item and why.
- **It works without a model.** With no model address, or a failed call, rules write the whole memo and the page says so.
- **The order is searched, not guessed.** Clinics come before money. When the best order is not proven, the page says so.
- **Silence is not proof.** A tool missing from the sign-in export cannot be switched off. The export has to cover it and show nobody for 14 days.

![Two lost weeks, the sites at risk, and the ways out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/two-companies-one-it/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser keeps the plan] -->|sent with every request| A[FastAPI]
  A --> I[inventory.py and usage.py read the files]
  A --> V[advice.py decisions, ways out, switch-off check]
  V --> P[plan.py order of work]
  P --> S[survivors.py which tool stays]
  A --> M[memo.py]
  M --> V
  M -.->|optional| L[OpenAI-compatible model]
```

## Stack

| Layer | Choice |
|---|---|
| Rules and API | Python 3.11, FastAPI, Pydantic |
| Screen | TypeScript, React 18, Vite |
| AI | Any OpenAI-compatible endpoint, optional |
| Tests | pytest, Vitest |

## Run it

Needs Python 3.11 or newer and Node 22. The page is then at http://localhost:8080.

```bash
cd web && npm ci && npm run build && cd ..
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
export LLM_GATEWAY_URL=...   # optional
uvicorn oneit.main:app --port 8080
```

## Technical details

- **Privacy:** the server stores nothing. The plan stays in the browser, so visitors never meet and a restart loses nothing. From a sign-in export only counts and the five latest sign-ins per tool are kept. The model gets tool names, dates and totals, never a person.
- **Order:** the planner goes through sets of finished work and keeps the best order for each set. Fewest site-days without a tool come first, then least money, then tools without multi-factor sign-in.
- **Letters:** a letter is safe with 7 days to spare, a number you can change.
- **Survivor:** a tool without multi-factor sign-in, or with patient data and no signed BAA, is not fit to stay. Then the three-year cost counts. Within 10%, the choice that moves fewer people wins.
- **Limits:** 60 tools, 20 retirements at once, 20,000 sign-ins and 2 MB per request. The team works on one retirement at a time. Prices grow by seat. The vendor's yes to an extension is assumed.
- **Tests:** cases worked out by hand, random plans compared with every possible order, the sample in different weeks, broken files, bad model answers and parallel visitors.
- **Not included:** sign-in, links to a directory or a contract system, sending letters, and legal advice on how long records must be kept.
