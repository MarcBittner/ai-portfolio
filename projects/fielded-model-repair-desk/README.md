# Fielded Model Repair Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fielded-model-repair-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)

A model that worked in testing goes wrong in the field, and the team must decide: fix the camera feed, adjust the
model, retrain it, or switch it off. This desk tries six repairs on the batch itself, scores
each one on hand-checked pictures, and says which may go out.

**Live demo: [fielded-model-repair-desk-demo.tanglement.dev](https://fielded-model-repair-desk-demo.tanglement.dev)**

All feeds, vessels and pictures are invented.

![Six camera feeds, with the drift alarm next to what hand-checked labels prove](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fielded-model-repair-desk/docs/screenshot.png)

## Try it

1. Read the first screen. Marrow Light has a loud drift alarm and is fine. Cape Dunn has no alarm and gets a third wrong.
2. Press **Start with Kettle Narrows**, then **Try six repairs**. The advice is **Correct the feed**, a config change. Fine-tuning is blocked.
3. In the row **Fine-tune on field labels only**, press **Ship anyway**, type a reason and press **Confirm**. The camera is then recalibrated. On the next batch the tuned model fails and the original returns.
4. Press **Ship:** Correct the feed. The same next batch holds.
5. Press **Back to all feeds**, then **Open** on Cape Dunn, then **Try six repairs**. Nothing is proven yet. Press **Read another round** (160 labels) twice, and **Retrain with home data** passes.

## What it does

| Part | What it does |
|---|---|
| Feeds | Drift alarm, the model's own confidence and the hand-checked result, side by side |
| Try six repairs | For one feed: six repairs with their gate, the advice and its likely cause, the next batch, the pictures it gets wrong, and a note for users |
| Set up a feed | Change camera gain, offset, noise, traffic mix and vessel type, and see which repair that needs |
| Your own data | The same check on two CSV tables, pasted or picked as files. **Load the pump sample** fills them |

**Must be right** and **May lose at home** in the header set the gate.

## How the AI is kept honest

- **Repairs are run, not guessed.** Each one is built and scored on the batch. The smallest one that passes points to the cause. It does not prove it.
- **Proof labels never teach.** Each round has 120 random labels for proof and 40 for teaching. The sample labels are the true answers, so they hold no human mistakes.
- **A lucky pass is rare.** A repair passes when the exact binomial lower bound clears the floor. An error rate of 5% is shared over six repairs and four rounds. This holds for one feed, with labels picked at random.
- **A good total is not enough.** The gate blocks a repair that loses more than two points (the default) on 800 home pictures, or a class proven to be found less than half the time. With very few labels a weak class can still slip through.
- **The written note is checked.** Code writes the decision line. A language model may explain it, but its text is thrown away if it uses a number outside the record or a phrase from a list of other actions. A right number in the wrong place is not caught. Without a model the screen shows a fixed text and says so.

![Six repairs for one feed, with the gate for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fielded-model-repair-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: keeps the visitor's choices] --> A[FastAPI]
  A --> S[Feeds and label plan]
  A --> T[CSV tables]
  S --> R[Repair bench: scikit-learn]
  T --> R
  R --> G[Gate: exact bounds, home loss, lost class]
  A --> N[Note check]
  N -. optional .-> L[Language model]
```

## Stack

| Layer | Choice |
|---|---|
| Models | scikit-learn logistic regression on a fixed grid of brightness and edge features |
| Statistics | NumPy, SciPy; no database |
| API | Python 3.11, FastAPI, Pydantic |
| Screen | HTML, CSS and JavaScript, no build step |
| Tests | pytest, Ruff |

## Run it

Needs Python 3.11 or newer. The page is then at http://localhost:8080.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn repairdesk.main:app --port 8080
```

## Technical details

- **Repairs:** the feed correction reads gain and offset from rows that are always open water. Retraining gives the field labels the same total weight as the home data.
- **Choice:** among repairs that pass, the one that changes least wins. More labels are advised only if, at today's rates, they could change the answer.
- **Privacy:** choices stay in the browser, so a restart does not lose them. The server writes no visitor data to disk and drops pasted tables after the answer. Feed settings may stay in memory. A language model gets the feed's name and counts, no pictures.
- **Language model:** set `LLM_GATEWAY_URL` to an OpenAI-compatible address, and `LLM_MODEL` if it needs a name.
- **Limits:** tables hold up to 2,000 rows and 40 number columns. Coming back with more labels is a looser test.
- **Data:** pictures are 24 by 24 pixels, drawn from fixed seeds.
- **Tests:** bounds and drift index worked out by hand, the right repair for each fault, rollback, damaged tables, and a language model that lies or disappears.
- **Not included:** sign-in, a real camera or model registry, larger networks, labelling on screen.
