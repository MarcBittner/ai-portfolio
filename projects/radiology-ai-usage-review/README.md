# Radiology AI Usage Review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://radiology-ai-usage-review-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An AI supplier's dashboard can say 99% while half the chest X-rays at a hospital trust are reported without anyone
looking at the AI. This app reads the study log, finds where each X-ray drops out, picks the fixes that land before the
contract review, and tests what may honestly be said to the trust.

**Live demo: [radiology-ai-usage-review-demo.tanglement.dev](https://radiology-ai-usage-review-demo.tanglement.dev)**

All trusts, readers, devices and studies are invented.

![Three figures that disagree, and the steps where X-rays are lost](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/radiology-ai-usage-review/docs/screenshot.png)

## Try it

1. Read the top of **Harrowfell Teaching Hospitals**. The dashboard says 99.0%, readers really used 50.2%, the contract asks for 75.0%. Press **Sent to the AI**: 219 X-rays called "XR Chest mobile" were never sent, a name first seen on 12 October 2026.
2. Open **What to fix first**. Two small fixes reach the target. A training day adds 1.7 points. Set **Change freeze from** to 10 December 2026: the routing fix slips to January, and the advice becomes "Do not promise 75.0% for 15 January 2027", with the first date that would pass.
3. Press **Reset sample data**, open **What to fix first** again, press **Agree this plan**, then **Load the log four weeks later**. One fix worked. The other is half done: mobile unit MOB-2 was missed, and a new plan covers it.
4. Open **What you may say**. "Studies flagged urgent are reported sooner" looks true in the raw figures and disappears when like is compared with like.
5. Open **Note to the trust** and add `Reports are 30% faster.` The check refuses the number and the claim, and **Copy the note** is switched off.

## What it does

| Part | What it does |
|---|---|
| Where use is lost | Counts each lost study once, at the first of four steps it fails, with the likely cause, start date and study numbers to show the PACS team |
| What to fix first | Picks fixes within your days, the change freeze and the review date, and lets you change each one or rule it out |
| What you may say | Tests five common review claims on the log |
| Note to the trust | A template or a model draft, checked as you type |
| Use your own log | Reads a CSV file or pasted text in the browser |

## How the AI is kept honest

- **The model only words the note.** Code finds the causes, the plan and the figures. The model gets those figures, not the log.
- **A draft is checked before you see it.** A number or date that is not in the plan, a missing request date, or a clinical claim means the draft is dropped. The plain template appears, with the reason.
- **Speed must hold like for like.** Flagged and unflagged studies are compared within the same referral source, with at least 20 on each side, and against 200 random shuffles of the flags.
- **Fixes are not simply added up.** A study saved at one step can still be lost at a later one. A fix counts only for the days it is live before the review.
- **It works without a model.** The template is used, and the screen says which of the two you are reading.

![The plan after an earlier change freeze](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/radiology-ai-usage-review/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  L[Study log, CSV] --> P[Row checks]
  subgraph Browser
    P --> A[Steps and causes] --> F[Plan]
    A --> C[Claims]
    F --> N[Note and its check]
    C --> N
  end
  N -->|figures only| S[FastAPI]
  S -->|LLM_GATEWAY_URL| M[Language model]
```

## Stack

| Layer | Choice |
|---|---|
| Rules | TypeScript, in the browser |
| Screen | React 18, built with Vite |
| Server | Python 3.11, FastAPI, httpx |
| Model | Any OpenAI-compatible endpoint, optional |
| Tests | Vitest and pytest |

## Run it

Needs Docker.

```bash
docker build -t radiology-ai-usage-review .
docker run -p 8080:8080 radiology-ai-usage-review
# optional: -e LLM_GATEWAY_URL=http://your-endpoint -e LLM_MODEL=your-model
```

## Technical details

- **Privacy:** a log is read in the browser tab and not uploaded. Only when you ask for a model draft, the figures, reader codes, device names and study descriptions in the note go to the server, which stores nothing. Files with patient columns or NHS numbers are refused, by column name and check digit. Free text is not searched.
- **State:** each tab has its own copy, so visitors do not affect each other. Reloading the page starts again.
- **Rows:** impossible rows, such as a result opened before it existed, are set aside with line and reason. Above 5% the app warns you to fix the export first.
- **Limits:** "used" means opened before the report was signed, not agreed with. The cause search finds groups that lose far more than the rest, not proof of why. Days until live, your days and the share opened after a display change are assumptions you can edit. Clock changes are not corrected.
- **Data:** ten weeks for each trust, from fixed seeds.
- **Tests:** the counting, planning, claim and note rules are tested on small cases worked out by hand. The server is tested with a model that is missing, broken or slow.
- **Not included:** sign-in, a CRM or PACS connection, sending the note.
