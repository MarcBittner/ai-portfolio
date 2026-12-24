# AI-assisted code change bar

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ai-assisted-code-change-bar.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

Code written with AI help arrives faster than a team can read it. This app checks one change
against a short team standard (spec, tests, reviewers, migrations and so on) and says whether
it can merge, and why.

**Live demo: [ai-assisted-code-change-bar.demo.tanglement.ai](https://ai-assisted-code-change-bar.demo.tanglement.ai)**

All changes shown are invented.

![The change bar with a case checked, one row per rule](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-assisted-code-change-bar/docs/main.webp)

## Try it

1. Open the live page. A passing case is already loaded and checked.
2. Press **Money path, one reviewer**. The verdict turns to block, and rule R4 shows the number of reviewers it found and the number it needs.
3. In the **Facts** box change `"reviewers": 1` to `"reviewers": 2`, then press **Run the check**. The verdict becomes pass.
4. Press **Block plus review item**, tick **also ask the shared free model**, and press **Run the check**. A model explanation appears under the built-in one, with the tier that answered and a verified or rejected mark. When the model is busy, the page says it was not used.
5. Press **Run the labelled-case eval** to see recall and precision for each verdict.

## What it does

| Part | What it does |
|---|---|
| Pick a case | Loads one of the sample changes, from a list or a shortcut button |
| Facts | The change as editable JSON: coverage, reviewers, flag, rollback and more |
| Run the check | Applies the rules and shows each one as pass, fail or unknown, with its evidence |
| Explanation | A built-in text; after a block or review it names up to three failing rules and their fixes |
| Eval | Scores the rules against the labelled sample cases |

The verdicts are block (a blocking rule failed), review (only softer rules failed), pass, and needs-info (a fact a rule reads is missing).

## Why it is built this way

- **Code decides the verdict, the model only explains it.** The verdict comes from rules written as data in `spec.json`. The model is asked only after a block or a review, and its reply does not change the verdict.
- **A missing fact stops the decision.** If a rule's field is absent or null, the answer is needs-info, even when another rule already fails. An empty string or a wrong value is not treated as missing.
- **The model's citations are checked.** A reply is marked rejected if no id in square brackets such as [R1] is found, or if one found did not fail. Only one id per bracket is read, so two ids in one bracket are missed. The rest of its text is not checked, and a rejected reply is still shown, with the mark.
- **A change in the rules is measured.** The eval command of `run.sh` fails if overall accuracy on the sample cases drops below `baseline.json`. The cases are few and were written to fit these rules, so a full score shows consistency, not real-world accuracy.

![A blocked change with the model's explanation and its verified mark](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ai-assisted-code-change-bar/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|facts as JSON| A[FastAPI app]
  A --> R[Rules from spec.json]
  R --> V[Verdict and evidence]
  A -->|block or review, when ticked| G[OpenAI-compatible gateway]
  G --> C[Citation check]
  A --> E[Eval against labelled cases]
```

## Stack

| Layer | Choice |
|---|---|
| App | Python 3.11 or later, FastAPI, Pydantic, Uvicorn |
| Page | One static HTML file with its own script |
| Data | JSON files in the package, no database |
| AI | Optional, a gateway that answers `/v1/chat/completions` without a key or a model name |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or later. The model box stays disabled unless `LLM_GATEWAY_URL` is set.

```bash
./run.sh setup
./run.sh test
PYTHON=.venv/bin/python ./run.sh eval
PYTHON=.venv/bin/python ./run.sh serve   # http://localhost:8040
```

## Technical details

- **Privacy:** the app has no database and writes no facts to disk. When the model box is ticked and the verdict is block or review, the failing rules with your values for them, and the visitor's network address, go to the gateway.
- **Rules:** there are 10. The first six block and the last four ask for review. The two-reviewer rule is titled for money paths, but it applies to every change, since no fact says which path a change touches.
- **Limits:** the facts are typed in, not read from a repository or a pipeline. Values are not type checked: coverage, reviewers or diff lines sent as text return a server error, and `1` counts as true.
- **API:** `GET /health`, `/api/config`, `/api/cases`, `/api/rules`, `/api/eval`, and `POST /api/check` with `facts` or a `case_id` (the case wins if both are sent).
- **Data:** the sample cases and their expected verdicts are in `spec.json`. All are synthetic.
- **Not included:** sign-in, history, and any hook into pull requests.
