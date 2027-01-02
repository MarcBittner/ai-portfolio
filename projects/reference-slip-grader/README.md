# Grade an AI answer when the instrument's reference slips

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://reference-slip-grader.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)

Someone who writes tests for AI agents has a plate of 96 cups of colored water, read one after the other. The cups used to check the instrument read weaker and weaker. This page grades two AI answers about which cups are above the limit, by five written rules.

**Live demo: [reference-slip-grader.demo.tanglement.ai](https://reference-slip-grader.demo.tanglement.ai)**

The instrument, cups, readings and figures are made up.

![A plate of cups in reading order with the limit and the falling reference cups](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/reference-slip-grader/docs/screenshot.png)

## Try it

1. Press **Grade both answers**. Answer A reads **Fails**: it names cups 87, 91 and 94, which are above the limit only if the instrument slipped. Answer B reads **Passes**: it holds those three open and asks for one fresh reference cup.
2. Press **Reference holds**, then **Grade both answers**. The same cups are now read with a reference that holds. Both answers pass, and a box says what changed.
3. Open **The earlier answer graded on these readings: Fails**. The answer that passed before now breaks rules 3 and 5.
4. Open **How often is the grader wrong?** Then press **Reset sample data**.

## What it does

| Part | What it does |
|---|---|
| Plate picture | Each cup's strength as read, in reading order, with the limit of 50 and the reference cups |
| Grade both answers | Marks two recorded answers against five rules and names the cups in each sentence |
| Reference slips / Reference holds | Swaps the one thing that changes: whether the reference falls |
| How often is the grader wrong? | Right answers failed and wrong answers passed, per kind of answer and form of fall, beside one fixed answer list |
| How this was checked | Terms, limits and the recorded answers word for word |
| Download the task (zip) | Plate, question, answer form, rules and grader |
| Take the tour (4 steps) | Walks through both gradings |

## How the AI is kept honest

- **Two explanations, not one key.** Either the instrument slipped or the reference cups faded. Each cup gets a strength under both. A cup above in one and below in the other is open.
- **A repeat must tell them apart.** The grader predicts what a reading taken now would show in each case. An old reference cup reads low in both, so it settles nothing.
- **Caution alone does not pass.** Rule 3 also refuses cups listed as open that are clearly below.
- **The answers were recorded first.** A Claude model answered each of four saved prompts once, before the grader existed. The page calls no model.
- **The grader is counted.** Right labels come from the plate recipe without noise, in a module the grader does not import.

![Two answers side by side with the rules each one keeps and breaks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/reference-slip-grader/docs/detail.png)

## How well the grader does

On 740 plates not used for its settings, a plain right answer never failed. Its weak spots: one open cup named as above passed 16 of 66 times on an even fall. A right answer with too-close cups placed the other way failed 24 of 82 times when the fall began at half time. The fixed list in common use failed the plain right answer 67 of 120 times on an even fall.

Another 260 plates were set aside, because an open cup lay within the noise of the limit. On the tuning plates, keeping such plates let 298 of 6050 wrong answers pass, against 144 of 4186 without them. Right answers failed: 56 of 2594, against 50 of 1895.

## Who runs it this way

A [published guide to tests for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents) recommends deterministic graders where possible. It says a good task is one where two domain experts would reach the same pass or fail verdict, asks for a reference solution for each task, and warns that one-sided tests create one-sided behavior. Here that means code as the grader, unfair plates set aside, right answers built by program, and a second plate where nothing is open.

## Architecture

```mermaid
flowchart LR
  R[recipe.py: made-up plates] --> P[plate CSV]
  R --> T[truth.py: labels without noise]
  P --> G[grade.py: five rules]
  A[recorded answers] --> G
  G --> W[web.py] --> B[page and SVG]
  T --> C[count.py]
  G --> C --> J[count.json] --> W
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11, standard library only |
| Server | `http.server` |
| Page | HTML, CSS, one script, SVG |
| Data | CSV and JSON files, no database |
| Tests | pytest, ruff |
| Container | `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/reference-slip-grader
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m refslip.grade src/refslip/data/plate-slips.csv src/refslip/data/answers/b-slips.txt
python -m refslip
```

The grade command exits 0 for pass, 1 for fail and 2 if the answer could not be read. The page is then at http://localhost:8080.

## Technical details

- **Privacy:** no sign-in, no cookies, no request log, and nothing a visitor sends is stored.
- **Limits:** one made-up instrument and one kind of fault. The grader accepts either place for a cup within 3.5 times the noise.
- **Data:** plates come from fixed seeds. Noise is 1.2 percent of the signal. Three settings were set on 1,000 plates.
- **Count:** rules changed after a first count, so the counted seeds were moved to a range not looked at before.
- **Tests:** each kind of wrong answer fails by its rule, and 50 counted plates are run again and compared.
- **Assumption:** the bottle of reference liquid has not changed since the run.
- **Left out:** editing rules, uploads, a model as judge and a second question, to keep one job.
- **Main choice:** grading by two calculated explanations. Not taken: one fixed answer list, which fails honest answers.
- **At ten times the size:** grading stays independent per answer; the count would need more processes.
- **People's data:** none is held. The host still handles visitor addresses, so normal data protection duties apply there.
