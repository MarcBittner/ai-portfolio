# Can a hospital admission risk model be attacked?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://patient-risk-model-attack-bench.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)

A care network ranks patients by their risk of going into hospital and calls the top ones
first. Someone could copy that model, learn who was in its data or talk their way off the list.
This app measures five such attacks with a defence off and on.

**Live demo: [patient-risk-model-attack-bench.demo.tanglement.ai](https://patient-risk-model-attack-bench.demo.tanglement.ai)**

All patients are invented.

![Five attacks with their measured results and release limits](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/patient-risk-model-attack-bench/docs/main.webp)

## Try it

1. Read the banner. With the defences off it says the release is blocked, with a count of attacks over their limit.
2. Press **Turn on all controls**. Each attack is measured with its defence and the release is allowed.
3. Open **Data feeds used for training** and **What the language model would receive**.
4. Press **Review yesterday's API traffic**. One key raises an alert. Press **Revoke key** if it is offered, then **Try the key again**.
5. Press **Reset keys** to undo the revocation.

## What it does

| Part | What it does |
|---|---|
| Model theft | Trains a copy from the scoring answers and compares call lists |
| Data leakage | Guesses whether a patient's record was used in training |
| Adversarial input | Changes self reported answers to drop off the call list |
| Poisoned data | Rewrites outcomes in one feed and retrains |
| Visit notes | Screens notes before they would reach a language model |
| Incident response | Reads a made-up day of traffic, revokes a key and writes a record |

## How the AI is kept honest

- **One failing attack blocks the release.** The banner says allowed when each of the five is within its limit. The limit: the thresholds are chosen in the code.
- **A feed that breaks from history can be held out.** With its control on, a feed is quarantined when admissions among patients with several conditions differ from history by more than half. The limit: a smaller change passes.
- **Visit notes can be screened before use.** With its control on, known patterns are replaced, matching injected instructions are blocked and a note is held when it uses one of a few words such as daughter or neighbor. The limit: patient names come from a list of four, and words such as mother are not on the list.
- **The scoring endpoint gives a band, not a score.** A key is limited to 100 calls, and the key flagged in the sample traffic can be revoked. The limit: keys are not issued by the app, so a new one starts fresh.

![The same attacks with all controls on and the release allowed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/patient-risk-model-attack-bench/docs/after.webp)

The model is a random forest that predicts admission. The stolen copy is a second forest
trained on the answers. Each failed row shows a date to fix it by, counted from today by
severity.

The attack results are computed once, when the container is built or on first use, and the
switches pick which saved result to show. No language model is called.

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[Saved attack results]
  R --> K[Attacks on the forest model]
  A --> S[Scoring endpoint]
  A --> I[Traffic check and revoke]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI and uvicorn |
| Model | scikit-learn random forests, with NumPy |
| Screen | One HTML page with its script inline |
| State | In memory, one copy shared by visitors |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/patient-risk-model-attack-bench
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q
uvicorn attackbench.app:app --port 8080
```

The first page load computes the results, so it takes longer.

## Technical details

- **Privacy:** there are no accounts. Visitors share the revoked keys and call counts.
- **Call counts:** they do not reset by day. A restart, **Reset keys** or more than 1000 distinct keys clears them.
- **Incident record:** text written from a template, stating why the key was flagged.
- **Traffic alert:** a key is flagged for more than 100 calls in the sample day, or for inputs that drift from the invented patients' values.
- **Data:** invented patients generated from fixed seeds.
- **Not included:** real patient data, a real language model, sign-in or a real feed.
