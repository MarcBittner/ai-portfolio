# A clothing box that learns what did not fit

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://petite-fit-box-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-000000?logo=nextdotjs&logoColor=white)
![React](https://img.shields.io/badge/React-20232A?logo=react&logoColor=61DAFB)

A shopper says the jeans were too long. The next box changes to match, and a stylist
approves it before it ships. It is built for shoppers 5 ft 4 in and under.

**Live demo: [petite-fit-box-desk.demo.tanglement.ai](https://petite-fit-box-desk.demo.tanglement.ai)**

All people and garments are invented.

![Fit feedback and the changed box](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/petite-fit-box-desk/docs/main.webp)

## Try it

1. The page opens on Maya with a note about her jeans. Press **Read feedback**.
2. Read **What changed**: her inseam target drops and the jeans are swapped.
3. Press **Sleeves swallowed her hands**, then **Read feedback**. Her sleeve target moves too.
4. Swap the jeans to one marked (fit risk), press **Approve all**, then **Send box**. It is not sent.
5. Swap the jeans back, press **Approve all** and **Send box**. The box is cleared to ship, though nothing is sent.

## What it does

| Part | What it does |
|---|---|
| Customer buttons | Three invented shoppers with sample notes |
| Feedback | The note, the fit signals read from it and who read it |
| What changed | Old and new targets and swapped picks |
| Stylist review of the next box | Five garments to swap, approve and send |
| Rules table | How well the built-in rules read 20 labelled notes |

## How the AI is kept honest

A model turns the newest note into fit signals. Code computes targets, ranking and the send check.

- **A quote has to be in the note.** A model signal with other words is dropped, as is a measurement the garment lacks. Limit: a real quote can still be labelled wrongly.
- **Rules read the note when the model cannot.** This covers a note first read with the model off, and a model that fails or gives no usable signal. Limit: the rules miss phrasings with no fit word, such as rolling up legs.
- **Rules add what the model missed.** A fit area the rules found and the model did not is added. Limit: the model can still read an area differently from the rules.
- **A poor fit needs a written reason.** The reason must be 10 or more characters. Limit: the text is not judged.
- **The send check uses the signals the browser sends, when there are any.** It does not ask the model again. Limit: a caller could edit those signals and loosen the check.

![A box held back for a fit risk](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/petite-fit-box-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> B[Box route]
  B -.newest note.-> M[Model endpoint]
  B --> R[Rules reader]
  M --> V[Quote and area checks]
  V --> F[Targets and ranking]
  R --> F
  P --> S[Send route]
  S --> C[Send check]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript, Next.js, React |
| Data fetching | TanStack Query |
| Style | Tailwind CSS |
| State | In the browser page |
| AI | A call, when configured, to a `/v1/chat/completions` endpoint |
| Tests | Jest |

## Run it

Needs Node and npm.

```bash
cd projects/petite-fit-box-desk
npm ci
npm test
npm run dev   # http://localhost:3000
```

To use a model, set `LLM_GATEWAY_URL` before `npm run dev`.

## Technical details

- **Privacy:** with the model on, the garment name, the note and the visitor's address go to the endpoint.
- **Limits:** the page keeps one note for each garment, cut to 400 characters. There is no database, so a reload starts over.
- **Timeout:** the model gets 25 seconds by default, set by `LLM_TIMEOUT_MS`.
- **Tests:** 12 tests, including a reading check on 20 labelled notes. They were written alongside the rules, so they do not estimate accuracy on real customers.
- **Not included:** real shoppers, orders or shipping.
