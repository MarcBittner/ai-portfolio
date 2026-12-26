# Model endpoint fix retest

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://model-endpoint-fix-retest-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A tester reports that a prediction service gives away its model and the people it was trained on.
The client rounds the scores, the tester's script now fails, and the finding gets closed too soon.
This app attacks the fixed service again, as an attacker who adapts would, and says what may be closed.

**Live demo: [model-endpoint-fix-retest-demo.tanglement.dev](https://model-endpoint-fix-retest-demo.tanglement.dev)**

The systems, people and customers are invented. The models are trained and attacked for real.

![Rounding stops the first script and not the attacker who adapts](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/model-endpoint-fix-retest/docs/screenshot.png)

## Try it

1. Press **Reset sample data**. The client now returns one decimal. **Your first script, run again** drops from 100% to 70.3%, but **An attacker who adapts** still copies the loan model: finding F-1 reads "Stays open".
2. Press **Only yes or no**. The first script gets nothing. The attacker still copies the model.
3. Set **Calls a key may make per day** to 20. F-1 now reads "Can be closed", but the limit also stops 4 of 5 honest customers. Set **Days until somebody notices** to 30 and it is open again.
4. Press **Hospital readmission**. One yes or no per person is enough to tell something about who was in the training data. Tick **Retrained carefully, so that the model cannot learn single rows by heart** and F-2 can be closed. F-1 cannot.
5. Press **Write the retest note** for the text to the client.

## What it does

| Part | What it does |
|---|---|
| Which endpoint is on the bench? | A logistic model for loans, a random forest for hospital readmission, or a model trained on your table |
| What did the client change? | Score detail, calls per day, keys, days until noticed, careful training |
| F-1 Copy the model through the endpoint | The first script before and after the fix, the adapted attacks, and how the copy improves with more questions |
| F-2 Tell who was in the training data | The same comparison, with the error margin |
| What the fix costs honest users | Right answers, ranking and blocked customers, before and after |
| Test with your own table | Trains and attacks a model on a CSV you paste or open |

## How the AI is kept honest

- **The attacks see only what the endpoint answers.** They get an object that applies the client's policy, counts questions and shuts at the limit. The limit: they assume an outsider knows the usual range of each field.
- **Closed needs proof.** A finding closes only when the result and its 95% error margin lie under the agreed bar. Otherwise it reads "Not settled", also when the limit allows more questions than were tried. The limit: it covers the attacks built here, and a new attack may do better.
- **The attacks are tested on models whose secret is known.** For a line with weights written by hand, the first script must find them, and labels alone must find their ratio. The limit: the forest attack has no such exact answer to compare with.
- **A model's note is checked before you see it.** A number that was not measured, or a wrong or missing verdict, throws it away, and fixed text is used. The limit: a true number in a wrong sentence passes, and so does a number written in words.

![Hospital model: careful training closes the leak, and the copy attack still works](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/model-endpoint-fix-retest/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page: holds the settings] --> A[FastAPI]
  A --> S[assess.py: runs and judges]
  S --> K[attacks.py] --> E[endpoint.py: policy and counter]
  E --> M[Model trained with scikit-learn]
  A --> N[note.py: writes and checks]
  N -. optional .-> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, TypeScript, Vite |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic |
| Models and attacks | scikit-learn, NumPy |
| AI | Optional gateway, `LLM_GATEWAY_URL` |
| Tests | pytest, Vitest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/model-endpoint-fix-retest
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
cd web
npm ci
npm run build
npm test
cd ..
pytest
uvicorn retest.main:app --port 8080
```

Then open http://localhost:8080. The API reference is at `/docs`.

## Technical details

- **Theft attacks:** solve the equations (the first script), fit one line to many rounded answers, walk along the yes/no line, and for a forest, train an own forest on the scores or labels. The cheap ones run five times; the middle result counts.
- **Leak attacks:** the score of the true outcome (the first script), whether the label is right, and how long it holds for changed copies.
- **Limits:** up to 10,000 questions against a logistic model and 2,000 against a forest. An own table needs 120 to 3,000 rows and 2 to 15 number columns.
- **Privacy:** an own table is trained on in memory and not kept on the server. With a gateway set, the note's facts are sent to it, never the table.
- **Gateway:** `LLM_API_KEY` and `LLM_MODEL` are optional.
- **Not included:** attacks on a real address, image or language models, sign-in, and detection of attackers.
