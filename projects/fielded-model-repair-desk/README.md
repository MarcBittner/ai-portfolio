# Fielded Model Repair Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fielded-model-repair-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)

A model that worked in testing goes wrong in the field, and the team must decide: fix the camera feed, adjust the
model, retrain it, or switch it off. This desk tries every repair on the real batch, scores each one on a few
hand-checked pictures, and says which may go out.

**Live demo: [fielded-model-repair-desk-demo.tanglement.dev](https://fielded-model-repair-desk-demo.tanglement.dev)**

All feeds, vessels and pictures are invented.

![Six camera feeds, with the drift alarm next to what hand-checked labels prove](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fielded-model-repair-desk/docs/screenshot.png)

## Try it

1. Read the first screen. Marrow Light has a loud drift alarm and is fine. Cape Dunn has no alarm and gets about a third wrong.
2. Press **Open** on Kettle Narrows, then **Try six repairs**. The advice is **Correct the feed**, a config change. Retraining is not proven, and fine-tuning is blocked.
3. In the row **Fine-tune on field labels only**, press **Ship anyway**, type a reason and press **Confirm**. In the next batch the camera has been recalibrated. The tuned model collapses and is rolled back, and the original returns.
4. Press **Ship: Correct the feed**. The same next batch holds.
5. Press **Back to all feeds**, open Cape Dunn and press **Try six repairs**. Nothing is proven yet. Press **Read another round (160 labels)** twice, and **Retrain with home data** passes.

## Screens

| Screen | What it does |
|---|---|
| Feeds | Drift alarm, the model's own confidence and the hand-checked result, side by side |
| One feed | Six repairs with their gate, the advice, the next batch, the pictures it gets wrong, and a note for the feed's users |
| Set up a feed | Change camera gain, offset, noise, traffic mix and vessel type, and see which repair that needs |
| Your own data | The same check on two CSV tables, pasted or picked as files |

**Must be right** and **May lose at home** in the header change the gate on every screen.

## How the AI is kept honest

- **Repairs are run, not guessed.** Each one is built and scored on the batch. The one that works points to the cause.
- **Proof labels never teach.** Each round has 120 random labels for proof and 40 for teaching. The split is made before any result is seen.
- **Few labels cannot overclaim.** A repair passes when the exact binomial lower bound clears the floor. The error rate of 5% is shared over six repairs and four rounds, so trying more does not make a lucky pass more likely.
- **A good total cannot hide a loss.** The gate blocks a repair that loses more than two points (the default) on home data, or a class proven to be found less than half the time.
- **The written note is checked.** Code writes the decision line. A language model may explain it, but its text is thrown away if it uses a number outside the record or names another action. Without a model a fixed text appears, and the screen says which one you read.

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

Needs Python 3.11. The page is then at http://localhost:8080.

```bash
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn repairdesk.main:app --port 8080
```

## Technical details

- **Repairs:** the feed correction reads gain and offset from rows that are always open water. The class mix is estimated from unlabelled answers by expectation maximisation. Retraining gives the field labels the same total weight as the home data.
- **Choice:** among repairs that pass, the one that changes least wins. More labels are advised only if they could still change the answer.
- **Privacy:** the server stores no visitor data. The browser keeps the choices, so a restart loses nothing. Pasted tables are not saved. **Reset sample data** clears the browser's copy.
- **Language model:** set `LLM_GATEWAY_URL` to an OpenAI-compatible address, and `LLM_MODEL` if it needs a name.
- **Limits:** tables hold up to 2,000 rows and 40 number columns. A table counts as one round of labels, so coming back with more is a looser test than on the sample feeds. Field rows must be picked for labelling at random.
- **Data:** pictures are 24 by 24 pixels, drawn from fixed seeds. The model is small, to retrain while you wait.
- **Tests:** bounds, drift index and class mix worked out by hand, the right repair for each fault, rollback and recovery, damaged tables, parallel visitors, and a language model that lies, breaks or disappears.
- **Not included:** sign-in, a link to a real camera or model registry, larger networks, and labelling on screen.
