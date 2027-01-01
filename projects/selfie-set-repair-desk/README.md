# Selfie set repair desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://selfie-set-repair-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![MediaPipe](https://img.shields.io/badge/MediaPipe-face_model-0097A7)](https://github.com/google-ai-edge/mediapipe)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

A face data project pays people for sets of selfies: some taken that day, some with the head turned, some from past years. A wrong date spoils the age data. Sending a good set back can cost you the contributor. This page reads what each file proves, then finds the fewest photos to ask for.

**Live demo: [selfie-set-repair-desk-demo.tanglement.dev](https://selfie-set-repair-desk-demo.tanglement.dev)**

The contributors, sets and rates are invented. The faces are rendered mannequins.

![A set that looks complete by its typed dates, with a timeline showing only nine months proven](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/selfie-set-repair-desk/docs/screenshot.png)

## Try it

1. Read set **2041**. By its typed dates it is complete. The files prove only 9 months between the old photos, and the brief wants 12. One photo is missing.
2. Press **Load the contributor's answer**. Your browser measures the file. The proven span grows to 86 months and the verdict becomes "Pay 10 photos: $7.00".
3. Press **Approve and pay**, then **Download the label sheet**. It lists each photo with its corrected label, the proof of its date and the person's age.
4. Untick **Accept chat-app copies as old photos**. Set 2044 goes from "Pay 8 photos" to "Ask for 1 photo".
5. Press **Check your own photos**, enter a date of birth and add selfies of your own.

## What it does

| Part | What it does |
|---|---|
| Sets to decide | Five sample sets with their verdict: pay, ask or close |
| What the old photos prove | A timeline of proven dates, typed dates and the span between them |
| Put right without asking | Swapped left and right, wrong typed dates, photos in the wrong tray |
| Project brief | The rules. Each change judges the sets again |
| Message to the contributor | The request in English, Spanish or German |

## How the AI is kept honest

- **The list of requests is the shortest.** A test makes 400 random sets. In each set that needs photos, answering the list completes it, and leaving out one answer does not. The limit: this assumes that each new photo is good.
- **A copy proves less than an original.** A chat app drops the camera date, so a copy counts only as "not later than the day it was received". It can be the older end of the span, not the newer. The limit: camera dates can be faked, and the page does not detect that.
- **Photos from before the 18th birthday are marked for deletion.** For set 2043 this leaves too little time, so the page closes it and names the day to invite the person again. The limit: it trusts the birth date and the photo dates.
- **The face model measures, code decides.** It finds faces and head angles. Rules then decide, and a photo it has not seen holds the verdict back. The limit: it does not check that two photos show the same person. A reviewer takes such a photo out by hand.
- **A model may reword the message, and code checks it.** A draft that loses a date or photo number, adds a number or speaks about money is replaced by fixed text. The page says which one you see. The limit: these are word checks, so a twisted sentence can pass.

![The same set after one photo came in, complete and ready to pay](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/selfie-set-repair-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  F[Photo files] --> M[measure.ts: camera date, face, angle, blur]
  M --> R[rules.ts: verdict and requests]
  R --> P[React page]
  P -->|requests only, no photo| A[FastAPI: message.py]
  A -. optional .-> G[Model gateway]
```

## Stack

| Layer | Choice |
|---|---|
| Page and rules | TypeScript, React 18, Vite |
| Face model | MediaPipe face landmarker, running in the browser |
| Server | Python 3.11, FastAPI, Uvicorn, httpx |
| Tests | Vitest, pytest, ruff |
| Container | Docker |

## Run it

Needs Python 3.11 or newer and Node 22.

```bash
cd projects/selfie-set-repair-desk/web
npm ci
npm test
npm run build
cd ..
python3 -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m uvicorn setdesk.main:app --port 8080
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to let a model reword the message. `LLM_MODEL` and `LLM_API_KEY` are optional.

## Technical details

- **Privacy:** photos are measured in the browser and are not uploaded. The message route takes counts, dates and photo numbers. Decisions stay in the browser tab.
- **Legal duties:** face photos can be biometric data. A real project needs consent, a deletion date and a rule on where the photos are kept. The page covers none of these.
- **Limits:** the blur, light and same-picture limits were set on the rendered photos and need tuning on real selfies. Only JPEG camera dates are read.
- **Assumptions:** a selfie counts for its day up to 6 hours past midnight, and a typed date may be 62 days off. Two head turns in the same direction count once.
- **Left out:** face comparison, because it creates the data that needs the most protection.
- **Main choice:** measuring in the browser instead of on a server. It costs the visitor a 7 MB download once.
- **At ten times the size:** the sets would need a database and a queue.
