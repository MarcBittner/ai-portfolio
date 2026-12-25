# Trial Photo Grade Review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://trial-photo-grade-review-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)

A study team testing a treatment for frown lines grades how deep the lines look in photos from
each visit. Before the grades are analysed, someone has to find the bad photos, the missing or
doubtful grades and the late visits. This app lists them for a reviewer to settle.

**Live demo: [trial-photo-grade-review-demo.tanglement.dev](https://trial-photo-grade-review-demo.tanglement.dev)**

The subjects, photos and grades are invented, and the photos are drawn by code.

![The review queue with one photo open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/trial-photo-grade-review/docs/main.webp)

## Try it

1. With study GL-201 chosen, press **Reset sample data**. The review queue lists its flagged records, and the results by arm are hidden.
2. Click record GL-201-103-30, type a reason in the box marked **Reason (required)** and press **Confirm investigator grade**. It is refused, because the photo is blurred. Press **Exclude photo**.
3. Click record GL-201-105-30. The investigator says severe and the model reads mild. The measured lines are drawn in blue. Type a reason, keep **Corrected grade** at "1 mild" and press **Correct grade**.
4. Press **Close remaining flags (demo shortcut)**. Response rates appear for each follow-up visit and arm with 95% intervals.
5. Press **Download analysis dataset (CSV)**. It has columns for the investigator grade, the model grade, the analysis grade and the review decision. Some cells are empty, such as the decision on a record that was not flagged.

## What it does

| Part | What it does |
|---|---|
| Review queue | Flagged records with their problem and state, plus missing visits |
| Record panel | The photo, the measured lines, the investigator grade, the model grade if the photo passes, photo measures and decision buttons |
| Results by arm | Responders per follow-up visit and arm, once no record is open |
| Audit trail | The latest decision for each record, with time and reason |

The checks cover photo quality, a repeated photo, a missing grade, a grade far from the model's
and a follow-up visit outside its window.

## How the AI is kept honest

- **The review queue is sent without the treatment arm.** The queue data leaves it out, so the review screen does not show it. The limit: the arms follow subject numbers in the public code, and the downloaded dataset lists them.
- **Results and the dataset stay closed while a record in that study is open.** The server refuses the download until then. The limit: after they open, a decision can still be sent again and changed, with the arm already seen.
- **The model raises a query and does not change a grade.** It queries a gap of two grades or more on a photo that passes the quality check. The limit: a gap of one grade raises nothing, and the model is trained and checked on drawn photos only.
- **A photo that fails the quality check can only be excluded.** It cannot be confirmed or corrected. The limit: the check uses fixed thresholds on brightness and sharpness, and the dataset still carries the model's reading of that photo.
- **A decision needs a reason and leaves the original grade in place.** The limit: a second decision on a record replaces the first, so the trail is not a full history.

![A record with a grade disagreement](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/trial-photo-grade-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[synth.py: drawn photos] --> V[vision.py: quality, lines, grade model]
  V --> T[study.py: flags, decisions, results, CSV]
  S --> T
  B[Browser page] --> A[FastAPI app]
  A -->|records and photos| T
  A -->|line overlay| V
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python 3.11 or newer, FastAPI, Pydantic, uvicorn |
| Vision | NumPy and SciPy, with Pillow for the images sent to the page |
| Model | scikit-learn logistic regression on three line measurements |
| Page | One static HTML file with plain script and CSS |
| Tests | pytest |

## Run it

Needs Python 3.11 or newer. Run these in the project folder.

```bash
pip install -e ".[dev]"
pytest
uvicorn photograde.app:app --port 8080
```

Then open http://localhost:8080. The model trains at startup. The API description is at `/docs`.

## Technical details

- **Model check:** trained on 320 drawn photos and checked on 200 others. The page shows exact agreement and weighted kappa. These say nothing about real skin.
- **State:** decisions are held in memory, shared by visitors and cleared on restart or **Reset sample data**.
- **Studies:** GL-201 and GL-305 run through the same checks, measures and file layout.
- **Tests:** photo faults, the planted data problems in both studies, decision rules, locked results and the dataset.
- **Not included:** sign-in, a database, validated-system controls.
