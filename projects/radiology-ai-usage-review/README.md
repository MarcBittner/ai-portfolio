# Radiology AI Usage Review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://radiology-ai-usage-review-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

An AI supplier's dashboard can say 99% while half the chest X-rays at a hospital trust are reported before the reader
opens the AI result. For the supplier's application specialist, this app finds where each X-ray
drops out, picks the fixes that land before the contract review, and tests what may honestly be said.

**Live demo: [radiology-ai-usage-review-demo.tanglement.dev](https://radiology-ai-usage-review-demo.tanglement.dev)**

All trusts, readers, devices and studies are invented.

![Three figures that disagree, and the steps where X-rays are lost](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/radiology-ai-usage-review/docs/screenshot.png)

## Try it

1. Read the top of **Harrowfell Teaching Hospitals**. The dashboard says 99.0%, readers really used 50.2%, the contract asks for 75.0%. Press **Sent to the AI**: 219 X-rays called "XR Chest mobile" were never sent, a name first seen on 12 October 2026.
2. Open **What to fix first**. Two small fixes reach the target. Training alone would add 1.7 points. Set **Change freeze from** to 10 December 2026: the routing fix slips to January and the advice becomes "Do not promise 75.0% for 15 January 2027". The first date that would pass is 24 January 2027.
3. Press **Reset sample data**, open **What to fix first** again, press **Agree this plan**, then **Load the log four weeks later**. Use is now 71.2%. One fix worked. The other is half done: mobile unit MOB-2 was missed, and the new plan covers it.
4. Press **Reset sample data** and open **What you may say**. "Studies flagged urgent are reported sooner" looks true in the raw figure, 72.7%. Within the same referral source only 0.5% is left, so the app says **Do not say it**.
5. Open **Note to the trust** and add `Reports are 30% faster.` The check refuses the number and the claim, and **Copy the note** is switched off.

## What it does

| Part | What it does |
|---|---|
| Where use is lost | Counts each lost study once, at the first of four steps it fails, with study numbers to show the PACS team |
| What to fix first | Picks the fixes that need the fewest of your days, around the change freeze and the review date |
| What you may say | Tests five common review claims on the log |
| Note to the trust | A template or a model draft, checked as you type |
| Use your own log | Reads a CSV file or pasted text in the browser |

## How the AI is kept honest

- **The model only words the note.** Code finds the causes, the plan and the figures. The model gets the figures and requests, not the log. Limit: a request can name reader codes.
- **A draft is checked before you see it.** An unknown number or date, a figure given as the wrong thing, a missing request date or a clinical claim drops the draft. The plain template appears, with the reason. Limit: claims are found by their usual words, so read it too.
- **Speed must hold like for like.** Flagged and unflagged studies are compared within one referral source, at least 20 on each side, and against 200 random shuffles of the flags. Limit: other patient differences are not ruled out.
- **Fixes are not just added up.** A study saved at one step can still be lost at a later one. A fix counts only for the days it is live. Limit: it assumes a steady number and mix of studies.
- **It works without a model.** The template is used, and the screen says so. Limit: a slow model is dropped only after 40 seconds.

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
  N -->|figures and requests| S[FastAPI]
  S -->|LLM_GATEWAY_URL| M[Language model]
```

## Stack

| Layer | Choice |
|---|---|
| Rules | TypeScript, in the browser |
| Screen | React 18, built with Vite |
| Server | Python 3.11, FastAPI, httpx |
| Model | An OpenAI-compatible address that needs no key, optional |
| Tests | Vitest and pytest |

## Run it

Needs Docker.

```bash
docker build -t radiology-ai-usage-review .
docker run -p 8080:8080 radiology-ai-usage-review
# optional: -e LLM_GATEWAY_URL=http://your-endpoint -e LLM_MODEL=your-model
```

## Technical details

- **Privacy:** a log is read in the browser tab and not uploaded. A model draft sends the figures and requests in the note to the server, which does not store them. A file with a patient column, or a column that is mostly NHS numbers, is refused.
- **State:** each tab has its own copy. A reload starts again.
- **Rows:** impossible rows, such as a result opened before it existed, are set aside. Below 100 eligible studies it gives no plan.
- **Limits:** "used" means opened before the report was signed, not agreed with. The log shows which group loses studies, not why. Lead times are assumptions you can edit.
- **Data:** ten weeks per trust, from fixed seeds.
- **Tests:** the rules, on cases worked out by hand, and the server with a missing, broken or slow model. No browser test.
- **Not included:** sign-in, a CRM or PACS connection, sending the note.
