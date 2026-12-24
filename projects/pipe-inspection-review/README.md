# Sewer pipe inspection with a person in the loop

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://pipe-inspection-review.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Fastify](https://img.shields.io/badge/Fastify-API-000000?logo=fastify&logoColor=white)](https://fastify.dev/)

Sewer crews film the inside of pipes, and someone watches the footage to find cracks, roots and
shifted joints. Here software marks suspected defects, a person checks each mark, and checked
findings become a work order.

**Live demo: [pipe-inspection-review.demo.tanglement.ai](https://pipe-inspection-review.demo.tanglement.ai)**

The town and the footage are invented. Visitors share one set of review marks.

![The risk map of pipes beside the footage of one pipe with boxes around suspected defects](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pipe-inspection-review/docs/main.webp)

## Try it

1. Press **Reset the demo**, then **Play footage**. A camera view moves down the selected pipe.
2. In the first list choose "Grade 4 or worse", and in the third choose **Within 100 m of the creek**. Pipes that do not match fade on the map.
3. Press **Draft work order**. It is blocked, and the message counts the labels nobody has reviewed. If it is not, pick another pipe with unreviewed labels.
4. Press **Run with the detector failing twice**. Two tries fail, the third works, and the run waits for review.
5. Press **Confirm all remaining**, then **Draft work order**. The run completes and the order appears. Then press **Score it on 200 labelled frames**.

## What it does

| Part | What it does |
|---|---|
| Which pipes need attention? | A map coloured by risk, filters, and the PostGIS query the filter stands for |
| Review the AI labels | Footage, the unrolled pipe wall, and controls to confirm, reject or relabel unreviewed findings |
| Draft the work order | A model draft or a fixed template, with the reason when a draft is rejected |
| The processing run | Ordered steps, a detector retry you can trigger, and a wait until the labels are reviewed |
| How good is the detector? | Precision and recall per defect type on labelled synthetic frames |

## How the AI is kept honest

- **A work order waits for review.** The server refuses the request while a finding on that pipe is unreviewed. The limit: there is no login, and one button confirms what is left.
- **Risk is arithmetic you can read.** The worst kept defect grade is multiplied by a consequence number from pipe size and distance to the creek and the school. The reasons are printed. The limit: the weights are invented.
- **A model draft is checked before it is shown.** A template replaces it if it is longer than 700 characters or writes a run of the digits 0 to 9 that the facts do not contain. The same happens if it uses crack, root or deposit when no defect of that type was kept. The limit: numbers written as words pass.
- **Detector mistakes are on show.** Look-alike shadows and glare are drawn into the footage, and the score table shows detected and correct counts. The limit: the detection rules were written against the same generator, so the scores say nothing about real footage.

![A work order written from reviewed findings, with the processing run beside it](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/pipe-inspection-review/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[Fastify API]
  A --> D[Detector on rendered frames]
  A --> S[(Findings in memory)]
  A --> W[Run workflow in process]
  S --> T[Fixed template]
  T -->|facts| G[Model gateway, optional]
  G --> C[Draft check]
  C -->|fail| T
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript and Fastify, with API docs served at `/docs` |
| Page | React 18, bundled with esbuild, drawing on canvas |
| Detector | Colour masks and shape rules, not a trained model |
| Model | An optional gateway set by `LLM_GATEWAY_URL` |
| Tests | `node:test` |

## Run it

Needs Node 22.

```bash
npm ci
npm run typecheck && npm test && npm run eval
npm run build
npm start   # then open http://localhost:8080
```

## Technical details

- **Model calls:** `/v1/chat/completions` on the gateway, with no key and no model name. Without a gateway the template is used.
- **Privacy:** the gateway also receives an `x-visitor-id` header.
- **State:** in memory, shared by visitors, and gone on restart. A POST body over 8192 bytes is refused.
- **Review:** relabelling keeps the detector's grade, and there is no way to add a defect the detector missed.
- **Map query:** the PostGIS statement is shown and not run. The demo has no database.
- **Not included:** no real video, no accounts and no Temporal server.
