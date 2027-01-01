# Which AI pilots paid off

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://which-pilots-paid-off-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)

Twelve AI trials are finished and there is money to roll out three. This page shows what each trial
supports in dollars a year, which three to take, which to stop, and what your own choice costs.

**Live demo: [which-pilots-paid-off-demo.tanglement.dev](https://which-pilots-paid-off-demo.tanglement.dev)**

The equipment maker, its sites and every figure are invented.

![Twelve ideas with what was promised, what the trial supports, and one word each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/which-pilots-paid-off/docs/screenshot.png)

## Try it

1. Three ideas are ticked, the three biggest promises. Press **Show what the pilots proved**. They were promised at $14.2 million a year. Their trials support $1.0 million. The best three support $6.6 million.
2. Open **Why** under **Sales forecast assistant**. The forecast is more accurate, but it changed 9 of 1,140 plans. About 1 in 5 would have to change.
3. Untick **Sales forecast assistant** and tick **Order reader for faxes and PDFs**. The page says this adds $2.6 million a year.
4. Press **The one page for the board**, then press any underlined figure to see its sum.

**Show me around (4 steps)** walks this path. **Reset sample data** starts over.

## Screens

| Screen | What it does |
|---|---|
| The twelve | Promise, supported value with its range, Scale, Measure longer or Stop, and one reason. Tick three to compare |
| The sum | One idea step by step: site by site, the log, the money, the correction. Weekly rows and log as CSV |
| The board page | One printable page of at most 200 words and one picture, written by code from your three |

## Why it is built this way

- **Before against after is not proof.** The change at the 8 sites without the trial is taken off the change at the 4 with it. The range uses one figure per site, not the week count. Groups that moved apart before get no figure.
- **Only a changed plan brings money.** The log shows what people did. The forecast's measure grades its suggestion, so its money follows the share of plans changed.
- **Hours are not money.** They count only up to the hours where finance named a post, overtime or contract that ends.
- **The best of twelve looks better than it is.** One normal model over all twelve pulls a noisy result further to the middle. The spread between ideas is weighed over a grid.
- **Three answers, not two.** 4,000 simulated runs with a fixed seed. Scale the best three. Stop an idea that is among them in fewer than 1 in 10 runs. That limit is our choice, set before the first run.

![The board page with each figure as a link](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/which-pilots-paid-off/docs/detail.png)

### What it gets right, and what not

300 made-up sets of twelve with known true effects, generated before the chooser was written. Each cell, in millions: true value of the three chosen, then how far the figure told to the board was above the truth.

| Way of choosing | Quiet trials | Middling | Noisy |
|---|---|---|---|
| Before against after | 3.67, +1.86 | 3.27, +2.08 | 3.36, +2.52 |
| With against without | 3.83, +0.11 | 3.47, +0.40 | 3.31, +1.37 |
| This page | 3.66, +0.02 | 3.24, -0.04 | 3.01, -0.11 |
| Its correction alone | 3.83, +0.01 | 3.45, -0.05 | 3.18, -0.10 |
| Its "cannot tell" rule alone | 3.66, +0.12 | 3.28, +0.38 | 3.10, +1.32 |

The gain is in the promise, not the pick. With noisy trials the page chooses worse than the simple comparison. The "cannot tell" rule also fires by chance on about 1 in 20 trials. These sets never drift, so here it only costs.

## Who runs it this way

Found by web search and read only as search summaries: none could be opened from the build machine. None gives these figures or the limit of 1 in 10.

- [British government guidance on evaluating AI](https://www.gov.uk/government/publications/the-magenta-book/guidance-on-the-impact-evaluation-of-ai-interventions-html): set a baseline early and describe the comparison group.
- [Columbia public health, difference-in-difference](https://www.publichealth.columbia.edu/research/population-health-methods/difference-difference-estimation): the comparison used here. Its parallel movement condition has no statistical test.
- [A Flexible Defense Against the Winner's Curse](https://arxiv.org/abs/2411.18569) and [Bayesian Hybrid Shrinkage](https://arxiv.org/abs/2511.06318): winners' results run high. Their methods differ from this one.
- [Greater Manchester paper on cashable savings](https://www.greatermanchester-ca.gov.uk/media/7451/gmca-cashability-discussion-paper-230303.pdf): a saving that can be banked differs from a benefit.
- [NIST AI Risk Management Framework](https://airc.nist.gov/airmf-resources/airmf/5-sec-core/), Manage 2.4: have a way to switch off a system that does not perform. Voluntary.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> R[run.py: one run]
  R --> M[maths.py: trial against comparison]
  R --> C[model.py: money and correction]
  R --> D[(ideas.yaml, weeks.csv, log.csv)]
  A --> P[pages.py: board and sums]
```

## Stack

| Layer | Choice |
|---|---|
| Page | One HTML page, plain JavaScript, no build step |
| API | Python 3.11, FastAPI, Uvicorn |
| Sums | NumPy |
| Data | One YAML file and two CSV files |
| Tests | pytest, ruff |
| Container | Docker, python:3.11-slim |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/which-pilots-paid-off
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests
pytest -q
python -m paidoff.score
sh start.sh
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** the server keeps nothing about a visitor. The three ticked ideas travel in the address. No sign-in, no typed text, no upload.
- **Limits:** parallel movement cannot be proved. 4 trial sites give wide ranges. A trial may not hold at full scale.
- **Data:** `python -m paidoff.make_data` writes the weeks and logs from a fixed seed.
- **Tests:** a second, plain sum of the effect; every board figure followed to its sum and the screen.
- **Assumption:** each trial has one measure, agreed beforehand, and a unit worth agreed by finance.
- **Left out:** idea intake, scores, staff capacity and roadmaps, because the question is which three.
- **Choice made:** a normal model over twelve results, not a model per site and week, which is harder to explain to finance.
- **At ten times the size:** weeks would move to a database and runs would be stored with their date.
- **Law:** no personal data is held, so no data-protection duty arises here. A real log naming staff would need one.
- **Out of scope:** uses on patients or inside devices follow other rules.
