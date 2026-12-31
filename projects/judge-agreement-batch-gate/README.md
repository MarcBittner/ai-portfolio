# Is this batch of judged AI answers good enough?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://judge-agreement-batch-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)

Whoever leads a project that collects people's choices between AI answers must decide if a batch can go to
the client. This page measures how far the judges agree, says deliver or hold, and shows where they split.

**Live demo: [judge-agreement-batch-gate.demo.tanglement.ai](https://judge-agreement-batch-gate.demo.tanglement.ai)**

The judgements are real public data. The client and the agreed limit are made up.

![A held batch with its agreement score and the limit](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/judge-agreement-batch-gate/docs/screenshot.png)

## Try it

1. Press **Check this batch**. You see **Hold** and a score of 0.558, under the limit of 0.667.
2. Under **The 5 where judges are furthest apart**, open **Read both answers and every judge's reason** on the first one. One judge ticked "A much better", the others chose B.
3. Press **Send these 5 back to be judged again**. The verdict turns to **Deliver** at 0.674. You would deliver 55 of 60.
4. Drag **Limit agreed with the client** to 0.800. It holds again, and the page says 15 of 60 have to be sent back in all.
5. Press **Reset sample data** to return to the first screen.

After the first press a tour of four short steps runs along the top.

## What it does

| Part | What it does |
|---|---|
| Check this batch | Counts the agreement score for 60 comparisons with 3 to 5 judges each |
| Verdict | Deliver if the score is at or above the limit, else hold |
| Limit slider | Sets the limit from 0.400 to 0.900 and states the cost in comparisons |
| Send these 5 back | Takes out the five with the widest gap and counts again |
| Disputed five | One dot per judge on a scale from A to B, with both answers and every reason |

## Who runs it this way

The score is Krippendorff's alpha, a measure of agreement that corrects for chance.

- Its author's [worked example](https://www.asc.upenn.edu/sites/default/files/2021-03/Computing%20Krippendorff%27s%20Alpha-Reliability.pdf) is the test for the number here.
- An annotation tool's [public guide to agreement metrics](https://prodi.gy/docs/metrics) lists it for checking labelled data before use.
- The bounds 0.667 and 0.800 are the [usual ones](https://en.wikipedia.org/wiki/Krippendorff%27s_alpha): below the first, discard the data; from the second, commonly rely on it.

## Why it is built this way

- **The score comes from a published library.** The `krippendorff` package counts it, treating the ticks as ordered steps. A test checks the published values 0.743 and 0.815.
- **The judgements are real and uneven.** They come from the preference file of [HelpSteer2 by NVIDIA](https://huggingface.co/datasets/nvidia/HelpSteer2), licence [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). It holds each judge's own tick and reason.
- **The batch was not tuned.** 60 were drawn with a fixed seed from the short comparisons, by `data/make_batch.py`. Those on sensitive topics, or about a named company or person, were left out after reading.
- **Sending back is shown for what it is.** Removing the widest gaps raises the score by itself. The page says so, and counts what is lost.
- **Visitors cannot disturb each other.** The server keeps no state. Each check is worked out from the limit and the number sent back.

![The comparisons where judges are furthest apart](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/judge-agreement-batch-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser page] -->|limit, number sent back| A[FastAPI]
  A --> G[agreement.py]
  G --> K[krippendorff library]
  J[(batch.json)] --> G
  P[Public preference file] -->|make_batch.py| J
```

## Stack

| Layer | Choice |
|---|---|
| Page | Plain HTML, CSS and JavaScript |
| API | Python 3.11, FastAPI, Uvicorn |
| Measure | krippendorff, NumPy |
| Data | One JSON file in the package, no database |
| Tests | pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/judge-agreement-batch-gate
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m agreegate
```

Then open http://localhost:8080.

## Technical details

- **Privacy:** no sign-in and no typed text. The server's request log is all it records about a visit. The source does not name the judges.
- **Limits:** one fixed batch. At most 45 comparisons can be sent back, so 15 always remain.
- **Data:** texts are as written, without formatting marks in the reasons. "Response 1" and "Response 2" are shown as A and B. To rebuild the batch, download `preference/preference.jsonl.gz` and run `python data/make_batch.py preference.jsonl.gz`.
- **Tests:** the published example, the hold, the recovery, the cost of a stricter limit, refused values and separate visitors.
- **Assumptions:** the ticks are ordered steps from -3 to 3. The gap of a comparison is the average distance between two of its judges.
- **Left out:** pay, staffing, a labelling tool, several projects and a model as judge.
- **Main choice:** one score for the whole batch. Not taken: a score per judge, because the source does not say who judged what.
- **At ten times the size:** the scores for every number sent back would be worked out once per batch and stored.
- **Legal:** the data licence asks for credit and a note of changes, both given on the page. The measuring library is licensed GPL-3.0.
