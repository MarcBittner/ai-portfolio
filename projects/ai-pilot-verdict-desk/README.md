# AI Pilot Verdict Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-pilot-verdict-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react)](https://react.dev/)

A health care review organization runs several AI pilots, and every sponsor reports hours saved. Often the tool got
the easy cases, the fastest nurses used it, or the errors fell on one group of members. This desk reads the case logs
and says which pilots may go to everyone, which need a repair, and which should stop.

**Live demo: [ai-pilot-verdict-desk-demo.tanglement.dev](https://ai-pilot-verdict-desk-demo.tanglement.dev)**

All pilots, reviewers and cases are invented.

![Five pilots with a decision, a fair count and an action for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-pilot-verdict-desk/docs/screenshot.png)

## Try it

1. Read the top line: **5 AI pilots report 41,690 hours saved a year. The case logs back 7,926.** Only the fax intake sorter may go live.
2. Open **Level of care suggestion**. On average it is within your limit, but for members under 21 the wrong results rise from 6.5% to 14.2%. Press **Leave out Under 21**. The pilot moves from **Fix first** to **Go live**, and the backed hours rise to 12,983.
3. Open **Prior authorization chart summary**. The reported 18.6 minutes shrink to 4.4 once easier cases and faster reviewers are taken out. Press **Check against the log** to hold the sponsor's own words against that.
4. Set **Running cost a year, $** to `85000` and press Enter. The saving now pays for itself, so this pilot moves to the front of **Where the second reads go**.
5. Press **Make the assignment sheet**, then **Download as CSV**. It gives each reviewer an equal share of cases with and without AI, so the next test is fair.

## Screens

| Screen | What it does |
|---|---|
| Decisions | One answer per pilot with the reason and the action, the detail behind it, the queue for second reads, and a note to leadership |
| Your own log | Takes a pasted or uploaded case log, names each row it cannot use, and decides on your pilots |

## How the AI is kept honest

- **Reviewers are compared with themselves.** The fair count sets the same reviewer on the same kind of case, with AI against without. Time spent later on fixes is counted.
- **An average cannot hide a group.** Every member group must stay within the limit you set for extra wrong results. A handful of clean reads is not proof: the desk says how many more it needs.
- **No picking winners afterwards.** You can leave out a group for safety, but only one that is worse or unproven. The server enforces this. The remaining cases must then carry the whole running cost.
- **A model finds claims, code judges them.** A quote that is not in the sponsor's text, or that lacks the number, is thrown out. Word rules read the same text, so the model cannot hide a claim they find. Without a model the word rules work alone, and the page says so.
- **The method is tested for false calls.** The tests simulate pilots that only break even, and pilots right at the error limit. They fail if more than 8% are waved through.

![The group the average hides, and the effect of leaving it out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-pilot-verdict-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: React, holds log and settings] -->|log and settings| L[FastAPI: log reader]
  L --> E[Evidence: time and wrong results]
  E --> D[Decisions, second reads, note] --> B
  B -->|sponsor text| C[Claim check]
  C -->|find claims| M[OpenAI-compatible model, optional]
  M -->|quotes| C
  E --> C --> B
```

## Stack

| Layer | Choice |
|---|---|
| API and rules | Python 3.11, FastAPI, Pydantic, SciPy for the t distribution |
| Front end | React 18, TypeScript, Vite |
| AI | Any OpenAI-compatible endpoint, called with httpx |
| Tests | pytest, Vitest, Ruff |

## Run it

Needs Docker.

```bash
docker build -t ai-pilot-verdict-desk .
docker run -p 8080:8080 ai-pilot-verdict-desk
# with a model: docker run -p 8080:8080 -e LLM_GATEWAY_URL=http://your-gateway ai-pilot-verdict-desk
```

## Technical details

- **Privacy:** the server stores no log. It travels with each request. A log with a column such as a birth date or member number is refused. Only the sponsor's text goes to the model endpoint, and only when one is set.
- **Time:** the range is a 90% t interval across reviewers, because going live means reaching reviewers who were not in the pilot. It needs at least 4 who worked both ways.
- **Wrong results:** compared within the same kind of case and member group, with a one-sided 95% bound. Several reads by one reviewer are treated as independent, which can make the bound a little too narrow.
- **Limits:** 20,000 rows, 12 pilots and 3 MB per log. More than 10% bad rows and the whole log is refused. Hours are turned into money at the staff cost, which is only true if the time is used.
- **Data:** 8,800 cases written by `tools/make_sample.py` from fixed seeds.
- **Tests:** results worked out by hand, the two simulations, bad logs, broken model replies, and the guided path through the API.
- **Not included:** sign-in, saved decisions, links to review systems, and any legal or clinical check of a tool.
