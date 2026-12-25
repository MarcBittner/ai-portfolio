# Subrogation recovery workbench

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://subrogation-recovery-workbench.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
![Node 22](https://img.shields.io/badge/Node_22-339933)
![Express](https://img.shields.io/badge/Express-000000)
![React 18](https://img.shields.io/badge/React_18-149ECA)

An insurer that pays a claim someone else caused can ask that party's insurer to pay it back.
This app ranks paid claims by what is worth chasing, shows why, drafts the demand letter and
checks its dollar figures against the case.

**Live demo: [subrogation-recovery-workbench.demo.tanglement.ai](https://subrogation-recovery-workbench.demo.tanglement.ai)**

The claims, carriers and limitation dates are invented. None of it is legal advice.

![The case list ranked by priority with one case opened](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/subrogation-recovery-workbench/docs/main.webp)

## Try it

1. On **1. Cases**, the open claims are ranked by priority. A fresh start has seven. Press **Texas or California** and the list narrows to three. Edit the filter box and press **Run query**. Text that is not valid JSON is reported.
2. Press case C-1001. It shows the evidence score, the limitation date and a warning that the date is 26 days away.
3. Press **Draft demand letter with AI**. The line under the letter says who wrote it, and the figure check reports what it found. When a model draft is rejected, the reason is shown and the template takes its place.
4. Press **All open cases**, then case C-1006, a hail claim with no third party. The draft button is disabled and the reason is shown.
5. On **2. Event pipeline**, press **Send a valid claim.paid event**, then **Send a malformed event**. The trace shows a letter being stored, and the bad event failing three times before it lands in the dead-letter queue. The pipeline is shared, so you may see earlier visitors' events.

## Screens

| Screen | What it does |
|---|---|
| Cases | Ranked claims, a filter box with presets, case detail, the draft letter and **Record demand as sent** |
| Event pipeline | Queue depths, a trace of the latest steps, failed messages and the stored demand documents |

## How the AI is kept honest

- **Dollar figures are compared with the case.** Digits placed right after a dollar sign, with at most one space, have to match the paid sum, the deductible, their total or the expected recovery. It misses "USD 500", and it reads "$500k" as 500.
- **A failing draft is swapped for a fixed template.** The draft also has to state the demanded amount, contain the words "30 days" and may not use the words sue, lawsuit, criminal or fraud. Other threatening wording passes.
- **The recovery rules are code, not the model.** The amounts paid, the fault share, the other policy limit, the limitation date and whether there is a third party set what is owed. The model receives the result and writes the words. The rules are simplified sample rules.
- **Cases with no route to recovery get no draft.** No third party, a passed limitation date, or an insured at 51% fault or more returns a refusal from the server as well as a disabled button.

![A drafted demand letter with the figure check below it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/subrogation-recovery-workbench/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  UI[React page] --> API[Express API]
  API --> Rules[Recovery rules]
  API --> Draft[Letter draft]
  Draft --> Gateway[Model gateway]
  Gateway --> Check[Figure check]
  Check --> Template[Fixed template on failure]
  API --> Sim[In-memory queues and object store]
  Sim --> Handlers[Screen and letter handlers]
```

## Stack

| Layer | Choice |
|---|---|
| Language | TypeScript |
| Server | Node 22 with Express |
| Page | React, bundled with esbuild |
| Data | An in-memory collection with a filter of `$or` and `$gte` style operators |
| Model | A chat completions gateway named by `LLM_GATEWAY_URL`, optional |
| Cloud shape | `serverless/template.yaml` (AWS SAM) |

## Run it

Needs Node 22.

```bash
npm install
npm run typecheck
npm test
npm run build
npm start
```

Open http://localhost:8080. Set `PORT` to change the port. Without `LLM_GATEWAY_URL` the letter comes from the template and the page says so.

## Technical details

- **Rules.** For a recoverable case, expected recovery is paid plus deductible, times the other party's share of fault, capped at their policy limit. For other cases it is zero. A recoverable case goes to arbitration when the other carrier is a signatory and the amount is $100,000 or less, otherwise to a demand letter. Priority rises during the last 120 days before the limitation date.
- **Today is fixed.** The app counts days from 20 December 2026, set in `src/data.ts`, so the sample dates keep their meaning.
- **Queues are a simulation.** `src/pipeline.ts` retries a failed message and dead-letters it on the third receive. It has no visibility timeout or batching.
- **The template is a design.** It names three functions, two queues that share one dead-letter queue, a private encrypted bucket and narrow policies. The repository has no Lambda entry file, so it does not deploy as is.
- **State.** Cases and the pipeline reset when the server restarts. There is no sign-in, so anyone who opens the page can record a demand.
- **Tests.** They cover part of the filter, the recovery arithmetic and refusals, the figure check, the dead-letter path, some of the HTTP routes and the shape of the template.

- **Not included.** Real claim data, real carriers, real limitation law, user accounts, and sending a letter to anyone.
