# Eye photo timeline review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://eye-photo-timeline-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A patient sends a phone photo of their eye from home. The app compares it with an earlier photo,
adds what the patient reported and proposes a next step. An optometrist can confirm, change or
reject it.

**Live demo: [eye-photo-timeline-review.demo.tanglement.ai](https://eye-photo-timeline-review.demo.tanglement.ai)**

All patients and photos are invented; the photos are drawn by code. This is not medical advice.

![A patient timeline with the proposed next step and its reasons](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/eye-photo-timeline-review/docs/main.webp)

## Try it

1. Patient A is loaded. Week 3 shows a new pale spot on the cornea, and the proposed next step is "see today", with the reasons listed.
2. Press **Confirm**, then **Show this patient's record** to see photo readings, symptoms, doses and your decision in one list.
3. Choose Patient B under **Patient**, then v1-raw-colour under **Pipeline**. A warm lamp now reads as a redder eye, and the review buttons are off.
4. Set **Pipeline** back to the version starting v2. Press **Too dark to read** or **Blurry photo**. The app asks for a new photo.
5. Press **Write with live model**, then look at the evaluation table at the bottom.

## What it does

| Part of the page | What it shows |
|---|---|
| Send a new photo | Five prepared photos, from a healing eye to a blurred one |
| Proposed next step | One of five steps, with the reasons and the checks run |
| Message to the patient | A fixed message that a model can reword |
| Optometrist review | Confirm, change or reject |
| Longitudinal record | Photo readings, symptoms, doses and reviews |
| Evaluation | Both pipeline versions on 32 labelled photo pairs |

## Why it is built this way

- **A bad photo is not compared.** A very dark, very bright or very blurred photo leads to a retake request. Symptoms or missed doses can outrank that request, and the old v1 pipeline has no such check.
- **Code picks the next step.** A model can reword the patient message. Code rejects drafts with digits or a few listed words. The check is short: "Do not come in today" would pass it.
- **A person reviews the proposal.** Confirm keeps the step, change picks another, and the page's Reject records "continue plan". There is no sign-in, so anyone on the page can be the optometrist. The app sends nothing to a patient.
- **Pipeline versions are scored on labelled pairs.** A version passes if it catches all 8 new spots and misses at most one case in each other group of 8. Code names the production version.
- **A warm lamp is partly corrected for.** The glint on the cornea serves as a white reference. It can fail on bright photos and was tested only on drawn ones.

![A warm lamp read as a redder eye by the old pipeline](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/eye-photo-timeline-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> A[FastAPI]
  A --> R[Drawn photo]
  R --> V[Quality check and measurements]
  V --> W[Follow-up rules]
  W --> O[Optometrist review]
  W -.->|optional| M[Chat completions endpoint]
  A --> E[Evaluation on 32 pairs]
```

## Stack

| Layer | Choice |
|---|---|
| Language | Python 3.11 or later |
| Server | FastAPI, Uvicorn and Pydantic |
| Page | One static HTML file with inline script |
| Photos | Drawn and encoded as PNG with the standard library |
| Data | Invented patients in code, reviews in memory |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
cd projects/eye-photo-timeline-review
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q
eye-timeline
uvicorn eye_timeline.api:app --app-dir src --port 8071
```

Then open http://localhost:8071 in a browser. To have a model reword messages, set `LLM_GATEWAY_URL` to the base address, without /v1, of an OpenAI-style chat completions service that needs no key and no model name.

## Technical details

- **Vision:** classical image processing stands in for a trained model. It finds the iris from its dark pixels.
- **Thresholds:** they were set on drawn photos, so the scores show behaviour and say nothing about clinical accuracy.
- **Privacy:** a configured endpoint gets a fixed instruction, the built-in message and a visitor id or the caller's address. It gets no photo.
- **State:** reviews are shared by all visitors, capped at 200 and reset on restart.
- **Evaluation:** the command above prints both versions and exits with an error if the production version is blocked.
- **Limits:** there is no upload of real photos, no clinic system and no notification.
