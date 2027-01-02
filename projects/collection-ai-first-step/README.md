# Which step of making a collection should AI take first?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://collection-ai-first-step-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A fashion brand wants AI in its daily work and must pick one step to start with. Saving the most hours is not
the same as having more styles (garment designs) ready for the store buyers. This app runs one whole collection
through the team, before and after, and shows the difference.

**Live demo: [collection-ai-first-step-demo.tanglement.dev](https://collection-ai-first-step-demo.tanglement.dev)**

The brand, its people and all figures are made up.

![The result for the tech pack: 33 to 39 styles ready, and the eight steps](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/collection-ai-first-step/docs/screenshot.webp)

## Try it

1. Choose **Tech pack** (the sheet with measurements and materials that the factory sews from) and press **Run the collection**. Styles ready go from 33 to 39, with 140 hours back. The longest wait in the team moves to selling pictures.
2. Choose **Concept drawings** and run again. 125 hours come back and only 1 more style is ready. The head of design now waits on more drawings to review.
3. Choose **Selling pictures** and run. This saves the most hours, 289, yet adds 4 styles, fewer than the tech pack.
4. Press **One-page playbook for Monday**, then **Print this page**. It fits on one sheet.
5. Go back and open **How often is this right? 40 made-up brands**, then the case where it was wrong.

## What it does

| Part | What it does |
|---|---|
| Four choices | The step AI drafts. Reviews and the factory's sample cannot be chosen |
| Result | One sentence, three figures and how low the AI share may fall before the answer changes |
| Eight steps | Hours of work and days of waiting for each, with the chosen step and the longest wait marked |
| What changes for people | Who checks the draft, who is trained, what stays with people |
| Playbook | The decision, the draft and its check, training weeks, the figure to watch, when to stop, rights |
| Reset sample data | Brings back the first visit. **Show me (4 steps)** gives a short tour |

## Why it is built this way

- **Hours are not days.** The eight steps share people, so a queue engine runs all 48 styles by working day. Styles get sent back, and the factory takes its weeks whatever AI does.
- **AI makes work too.** Every draft is checked by a named role, and that time is in the run. More concept drawings also mean more work for the head of design.
- **It can say no.** Two steps less than 2 styles apart give "Too close to call". A gain under 2 styles gives "No step brings more styles", with the reason. These margins are fixed in `verdict.py`.
- **The method sees only the record.** It estimates working times and each person's pace from last season's CSV. A test stops it from importing the generator, which holds the true values.
- **It was counted, and it is often wrong.** On 40 made-up brands it names the right answer in 27. The rule "take the step that saves the most hours" does in 16. Where the biggest step really is best, the rule wins: 9 of 10 against 4.

![The count on 40 made-up brands and one case where the page was wrong](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/collection-ai-first-step/docs/detail.webp)

## Who runs it this way

Teams commonly draw the current path, then a future one, and measure work time against waiting. Starting points:

- [Lean Enterprise Institute: value stream mapping](https://www.lean.org/lexicon-terms/value-stream-mapping/)
- [EPA: Lean and Environment Toolkit, chapter 3](https://www.epa.gov/sustainability/lean-environment-toolkit-chapter-3)
- [University of South Carolina: lean measures](https://www.sc.edu/about/offices_and_divisions/human_resources/docs/lean_measures_usc_ver2.pdf)
- [Garment sample types](https://techpacker.com/blog/12-types-of-garment-samples-you-should-know-about-for-apparel-production/) and [how to make a tech pack](https://www.shopify.com/blog/how-to-create-a-tech-pack)
- [SimPy: shared resources](https://simpy.readthedocs.io/en/latest/topical_guides/resources.html)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> S[service.py: words and figures]
  S --> V[verdict.py: the answer]
  S --> E[estimate.py]
  E --> R[(last_season.csv)]
  V --> Q[engine.py: queues]
  E --> Q
```

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML file with plain JavaScript |
| API | Python 3.11, FastAPI, Uvicorn |
| Engine | `heapq` and `random` from the standard library |
| Data | CSV and JSON files in the repository |
| Tests | pytest, ruff, and SimPy as an outside check |
| Container | `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/collection-ai-first-step
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
PYTHONPATH=src uvicorn collection.api:app --port 8080
```

## Technical details

- **Privacy:** no sign-in, no uploads, no cookies; a visit is not kept.
- **Runs:** each press plays the collection 200 times before and after, with the same chance in both. The comparison of all four steps is worked out once.
- **Tests:** three collections worked out by hand, ten compared with SimPy day for day, and the 40 brands run again.
- **Data:** the record holds rounded hours, some missing days and two dropped styles.
- **Assumptions:** the AI share and checking time are guesses, listed on the page. Working days, no holidays.
- **Fair count:** the 40 brands start at seed 5000. Earlier seeds were used while building.
- **Left out:** upload of a real record, several steps at once, money and a picture generator.
- **Main choice:** a run through queues. Not taken: adding up saved hours, which misses where styles wait.
- **Ten times the size:** 480 styles would need fewer plays or a stored result.
- **Real data:** a brand's record of who did what is personal data, so data protection and staff consultation rules would apply.
- **Rights notes:** the playbook links its sources. This is no legal advice.
