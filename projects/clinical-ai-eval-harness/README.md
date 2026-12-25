# Clinical AI eval harness

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://clinical-ai-eval-harness.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)

Before a change to a medical sorting system goes out, someone has to show it did not get worse.
This app scores four such systems on patient records where doctors sometimes disagree. The four
are small rule sets that stand in for AI models.

**Live demo: [clinical-ai-eval-harness.demo.tanglement.ai](https://clinical-ai-eval-harness.demo.tanglement.ai)**

All patient records and doctor opinions are invented.

![A blocked candidate with its score for each kind of record](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinical-ai-eval-harness/docs/main.webp)

## Try it

1. Press **Run eval**. The baseline passes the gate, with a score for each slice (kind of record) and the grader's error rate.
2. Under **Candidate**, pick `v3-audio-light` and press **Run eval**. It ignores call transcripts. The gate blocks it and names `audio` and `multimodal`.
3. Press **open** on a failed case. You see the record, the doctors' opinions, the answer given and the grader's reason.
4. Pick `v4-key-reader`, untick **De-cue records** and run. Before any test cases are added, it passes by reading answer keys left in the records. Tick the box and run again: it is blocked.
5. Under **Failure clusters**, press **Add as test case**. Those records join later runs as a `regression` slice. The demo is shared, so other visitors get them too.

## What it does

| Part | What it does |
|---|---|
| Candidate | With **Grader** and **De-cue records**, sets up a run |
| Score by slice | Shows the scores under the gate verdict, with a table of right and wrong labels |
| Failed cases | Lists misses with a failure type; each one opens in full |
| Failure clusters | Groups misses by type and turns a group into test cases |
| Grader audit | Compares the grader with human verdicts and shows disagreements |
| Run registry | Lists stored runs, with a **Re-run** button that rebuilds a report and compares it |

## How the AI is kept honest

- **A grader below 85% agreement or a kappa of 0.70 is refused.** Kappa measures agreement beyond chance. The check uses 30 human-labelled examples. The limit: the grader that passes still disagrees with them 13.3% of the time.
- **With De-cue records ticked, lines with known answer cues are removed before scoring.** The patterns look for text such as "answer key" or "benchmark". The limit: other leaks and other spellings pass.
- **The gate blocks a core slice under 0.70, or a slice more than 0.05 below the baseline.** The limit: the added `regression` slice has no floor, and the gate does not use the grader's verdicts.
- **A label scores the share of the three doctors who agree with it.** Records where they split are marked contested. The limit: the opinions were written for this demo.
- **The model button does not change the score.** With a gateway set, it asks a model for a second opinion. The limit: the model's reply is not checked.

![The grader audit with agreement, kappa and the disagreements](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/clinical-ai-eval-harness/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI app]
  A --> R[registry.py and SQLite]
  R --> E[evaluate.py]
  E --> D[decue.py]
  E --> G[graders.py]
  A -->|model button| M[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Web | FastAPI, Pydantic and Uvicorn, with one static HTML page |
| Storage | SQLite |
| Model | Optional gateway set by `LLM_GATEWAY_URL` for the model button |
| Tests | pytest |

## Run it

Needs Python 3.11 or later. From the repository root:

```bash
cd projects/clinical-ai-eval-harness
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
clinical-eval                              # baseline, exit 0
clinical-eval --candidate v3-audio-light   # blocked, exit 1
uvicorn clinical_eval.api:app --port 8080  # then open http://localhost:8080
```

## Technical details

- **Records:** 80, with 20 in each of the `note`, `scan`, `audio` and `multimodal` slices. 8 are contested, and 60 carry an answer-key header. Scans and calls are text descriptions.
- **Grader:** the `rubric-judge` checks the cited phrases against the record, with a simple word rule for negation, and against the label. It can be wrong, for example when a warning sign is left uncited. `naive-judge` accepts anything and is refused.
- **Run history:** a run made with **Run eval** that is not refused is stored with a hash of the records and a hash chained to the run before. The hashes are not signed. History is lost when the app restarts, even with `DATA_DIR` set.
- **Command line:** `clinical-eval` exits 1 when the gate blocks and 2 when the grader is refused.
- **Privacy:** there is no sign-in. The model button sends the record with cue lines removed, the label, the cited phrases and an address taken from the request to the gateway.
- **API:** FastAPI lists the endpoints at `/docs`.
- **Not included:** real models as candidates, and images or sound.
