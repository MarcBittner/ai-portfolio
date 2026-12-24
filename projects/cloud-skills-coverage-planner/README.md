# Cloud Skills Coverage Planner

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://cloud-skills-coverage-planner-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A small team runs a cloud platform, and some parts of it are understood by one person or by nobody.
This app compares what each part needs with the certifications the team holds, scores the gaps, and
suggests who should study what next. It also points out weak spots in the platform's design.

**Live demo: [cloud-skills-coverage-planner-demo.tanglement.ai](https://cloud-skills-coverage-planner-demo.tanglement.ai)**

The platform and the team are invented. You can put in your own.

![Skill gaps of the sample platform, highest risk first, with the risk before and after the plan](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-skills-coverage-planner/docs/main.webp)

## Try it

1. Press **Analyze the sample platform**. The risk is 42 now and 3 after the plan. Under **Skill gaps**, the top two rows are on-call skills that nobody is certified in.
2. Open **Design review**. Six findings are listed. The first says the orders database holds state in a single zone.
3. Open **Certification plan**. The first step is a two-week course that someone is already studying. It takes the risk from 42 to 30.
4. Press **Bring your own JSON**. In the text, find `"cka"` under `certs`, delete it with its quotes and press **Analyze**. The risk is now 60, and 9 after the plan.

## Screens

| Screen | What it does |
|---|---|
| Skill gaps | Lists each skill a component needs, who is certified in it, and the risk |
| Design review | Flags single-zone data, missing alarms, parts not defined as code and shared datastores |
| Certification plan | Up to six steps, each with a person, a certification, the weeks and the risk removed |
| Team | Shows what each person holds and is studying |

## Why it is built this way

- **One certified person is still a risk.** A skill nobody holds counts three times the importance of the component. A skill one person holds counts once, and two people clear it. Limit: a certification stands in for real skill, and two holders clear the risk even if both are away.
- **The plan is checked by the scoring rule.** After the last step the whole platform is scored again with the planned certifications added. Limit: the check assumes that people pass, and that they stay.
- **Quick wins come first.** Each step is the one that removes the most risk per week of study. Study already started counts as half the weeks. Limit: it looks one step ahead. In a test on random teams, some other sets did as well in fewer weeks.
- **A misspelled skill is refused, not skipped.** An unknown skill or certification stops the analysis and is named in the message. Limit: two people with the same name are accepted and count as one person.

![The certification plan with the risk before and after each step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/cloud-skills-coverage-planner/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|platform and team as JSON| F[FastAPI]
  F --> V[Input checks]
  V --> C[Risk score]
  V --> D[Design rules]
  C --> P[Study plan]
  P -->|score again| C
  C --> B
  D --> B
```

## Stack

| Layer | Choice |
|---|---|
| API | Python 3.11, FastAPI, Pydantic, Uvicorn |
| Page | One HTML file, no framework |
| Data | Certifications, skills and the sample are in the Python source, no database |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. No database and no key.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn cscp.api:app --port 8080   # http://localhost:8080
```

## Technical details

- **Your own input:** a list of components and a list of people, in the format of the sample. `POST /api/analyze` takes the same JSON, and `/api/catalog` lists the names it knows.
- **What it knows:** 7 certifications and 21 skills. The weeks and the skills per certification are estimates written into the code, not figures from the exam providers.
- **Smallest set:** the plan screen also names a set that would cover each missing skill once if one person took it all. By the app's own rule, a skill with one holder is still a gap. The code picks the fewest certifications first and compares weeks only among sets of that size.
- **Design rules:** four fixed checks on what the input says. The app does not look at a real cloud account.
- **Privacy:** there is no sign-in. The input is analyzed in memory and not stored.
- **Tests:** scoring, each design rule, the plan and its second score, refused input, and one full request.
- **Not included:** exam dates, cost, workload, and practical experience without a certificate.
