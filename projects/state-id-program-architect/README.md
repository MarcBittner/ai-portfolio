# State digital ID program planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://state-id-program-architect.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)

A state agency planning a digital ID has rules from law and policy, a fixed budget and a
date. This app checks a proposed design against them, finds the cheapest design that meets
the rules, and writes the director a short briefing.

**Live demo: [state-id-program-architect.demo.tanglement.ai](https://state-id-program-architect.demo.tanglement.ai)**

The three agencies, their rules and each figure are invented.

![A vendor proposal checked, with failing rules marked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/state-id-program-architect/docs/main.webp)

## Try it

1. Press **1. Check the vendor's proposal**. Six checks fail, and the design costs $2,270,000 against $1,150,000 funded.
2. Press **2. Find the cheapest design that works**. It meets each requirement for $1,120,000 but takes 42 weeks against 40. The page lists ways out, such as two more weeks or dropping a requirement.
3. Press **3. Brief the director**. A short briefing appears with a label naming its source, and the facts under it.
4. Press **4. Answer an executive's question** for a reply about replacing the old records system.
5. Press **5. Add a rule from policy text**. A screen reader rule joins the licensing board, which then fails one check.

## What it does

| Part | What it does |
|---|---|
| Agency | Picks one of three agencies and shows its requirements, budget and deadline |
| Design | Nine decisions, each with options to choose |
| Result | Pass or fail for each rule, the cost and a phased schedule |
| Director's briefing | A few plain sentences from the computed facts |
| Executive questions | Answers to five guided topics |
| Eval | Checks of the rules, the search and the policy sentences |

## How the AI is kept honest

- **The rules decide pass or fail.** Each requirement is a short test on the chosen options. A model may word the briefing and answers, or pick a requirement for a sentence, but it does not grade a design.
- **Model wording is screened for new figures.** A reply with a number of two or more digits that is not in the facts is replaced by those facts. Single digits, number words and a real figure used wrongly get through.
- **The cheapest design comes from trying each combination.** All 8,748 are ranked by failed requirements, then missed limits, cost and weeks. The answer holds for this option table and these invented prices.
- **A policy sentence maps to a fixed list.** Keyword rules go first, and a model's pick counts only if it is on the list. Keywords match by accident: the word login counts as tracking.

![The cheapest design, with the priced ways out](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/state-id-program-architect/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Rules and search]
  A --> I[Policy sentence intake]
  A --> E[Briefing and answers]
  I -.optional.-> G[LLM gateway]
  E -.optional.-> G
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11, FastAPI and Pydantic |
| Page | One static HTML file |
| Model | A gateway named by `LLM_GATEWAY_URL`, optional |
| Tests | pytest and an offline eval |

## Run it

Needs Python 3.11 or newer. The server listens on port 8032.

```bash
cd projects/state-id-program-architect
./run.sh setup
./run.sh test
./run.sh eval
./run.sh serve
```

## Technical details

- **Schedule:** three phases run one after another, and the decisions inside a phase run side by side. A line over $250,000 needs a competitive bid, which adds 12 weeks.
- **Ways out:** when only the limits fail, the page prices funding the gap. It also prices dropping one requirement at a time where that gives a passing design.
- **Without a model:** the facts are shown as written.
- **Eval:** 18 hand-labelled design changes, a search check against 400 random designs per agency and 17 policy sentences. The sentences were written by the same author as the keyword rules.
- **Data:** the server keeps no database. The page sends its current design with each check, search, briefing and question.
