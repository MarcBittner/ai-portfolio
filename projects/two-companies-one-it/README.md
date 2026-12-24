# Two Companies, One IT

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://two-companies-one-it-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

When one clinic group buys another, IT inherits two of everything. Cancel an old tool too late and it renews for a year.
Cancel too early and a clinic opens without phones. It tells the head of IT which tools stay,
in what order the others go, and which notice letters are safe to send this week.

**Live demo: [two-companies-one-it-demo.tanglement.dev](https://two-companies-one-it-demo.tanglement.dev)**

Both companies and all their data are invented.

![This week's decisions, with the order of work below](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/two-companies-one-it/docs/screenshot.png)

## Try it

1. The first screen says "Harbor on-site directory would renew for $46,800". Its notice is due on Friday, but two other tools still need it. Press **See the ways out**. Each has its own date, cost and side effects.
2. Press **Use this** on the advised way, "Repoint Harbor laptop management now". Then press **Mark notice sent**.
3. Under **Order of work**, click the first two weeks, now lost. Two rows turn red. 14 sites would be without desk phones for 5 days, and 12 sites without the directory for 6.
4. At the top, press **See the ways out** for the phones. One week of outside help costs $3,800 and saves both. Press **Use this** and the red is gone.
5. Under **Side by side**, click **Harbor fax server** and press **Switch it off**. It is refused: two people at one clinic still sign in before 8 a.m., and 412 patient records are missing from the archive.

## What it does

| Part | What it does |
|---|---|
| To decide in the week | Letters due, renewals, sites at risk, patient data without a signed agreement (BAA), tools on neither list |
| Order of work | Every retirement on a timeline, with notice dates, contract ends and lost weeks |
| Side by side | Both tools for each job, the advised survivor and why. Change it and the plan follows |
| A tool | Its facts, the three-year cost, and the check before it is switched off |
| Use your own files | Your own sign-in export and tool lists as CSV |
| Put it in writing | A decision memo for an executive or a HIPAA auditor |

## How the AI is kept honest

- **Rules decide, a model only words the reasons.** The order, dates, money and memo headings come from code. They are only as good as the facts you enter.
- **Each reason is checked against its own facts.** A new number or date, a missing tool name, "approved", or a known phrase against the decision puts the rule's own text back, and the page says why. A wrong sentence without such a sign can pass.
- **It works without a model.** With no address, or a call that fails or takes over 20 seconds, rules write the memo and the page says so. That text is plainer.
- **The order is searched, not guessed.** Clinics come before money. If the search was cut short, the page says the order is not proven best.
- **Silence is not proof.** To switch a tool off, the sign-in export has to cover it, be at most 7 days old and show nobody for 14 days. Use without a sign-in stays unseen.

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
| AI | Optional: an OpenAI-compatible address that needs no key and no model name |
| Tests | pytest, Vitest |

## Run it

Needs Python 3.11 and Node 22. The page is at http://localhost:8080.

```bash
cd web && npm ci && npm run build && cd ..
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn oneit.main:app --port 8080
```

For a model, set `LLM_GATEWAY_URL` to its address first.

## Technical details

- **Privacy:** the server keeps no files and no database. The plan stays in the browser. The model gets tool names, dates and totals, not people.
- **Order:** fewest site-days without a tool, then least money, then room to spare on letters already sent. A letter is safe with 7 days to spare, a number you can change.
- **Survivor:** a tool without multi-factor sign-in, or with patient data and no signed BAA, is not fit to stay. Then the lower three-year cost wins, or within 10% the one that moves fewer people.
- **Switch-off:** a tool that others still need stays on, also when a repoint is only planned.
- **Limits:** 60 tools, 20 retirements at once, 20,000 sign-ins and 2 MB per request. One retirement at a time. Prices grow by seat. Vendors are assumed to accept an extension.
- **Tests:** cases worked out by hand, small random plans against every possible order, broken files, bad model answers.
- **Not included:** sign-in, links to other systems, sending letters, legal advice.
