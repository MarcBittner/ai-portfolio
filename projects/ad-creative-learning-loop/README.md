# Ad creative learning loop

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ad-creative-learning-loop.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)](https://expressjs.com/)

A small team writes ads, runs them, and then forgets what it learned. This app writes three
ads at a time for a brand, scores them against simulated results, and proposes lessons. A
person approves the lessons it may use for the next batch.

**Live demo: [ad-creative-learning-loop.demo.tanglement.ai](https://ad-creative-learning-loop.demo.tanglement.ai)**

The brand, its reviews and the performance numbers are all invented.

![A batch of three ads with their simulated results and the lessons waiting for review](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ad-creative-learning-loop/docs/main.webp)

## Try it

1. On the **Paid social feed** tab, press the **Write batch** button, numbered 1. Three cards appear, each with a hook type, a line and the footage it runs over. A card says whether the model or the template writer wrote it.
2. Press **2 · Run it for a week (simulated)**. Each card gets impressions, purchases, a purchase rate and a cost per purchase.
3. Write and run a second batch. When the results clear the bar, lessons appear under "Lessons the agent may remember". Press **Approve** on one and **Reject** on another.
4. Press **Fast: 3 rounds, approve all**. It goes through three rounds, using the template writer for each new batch, and approves the waiting lessons on this tab. The chart shows each batch's average and best ad.
5. In the **Agent log**, open a step that begins "Model wrote the lines" to read the prompt and the reply. Then try the **Short video (organic)** and **Email subject line** tabs.

## What it does

| Part | What it does |
|---|---|
| Brand context | Lists facts, voice, customer quotes, footage and banned phrases |
| Channel tabs | Keep separate batches and lessons, with their own length limit and score |
| Batch cards | Show the hook, why it was chosen, the line, who wrote it and the results |
| Lessons | Proposed by code, then approved or rejected by a person |
| Agent log | Recent plan, write, check, run, learn and review steps |
| Start over | Clears your batches, lessons and log |

## How the AI is kept honest

- **Code picks what to test, the model only writes the words.** A planner chooses the hook types and footage. Once a hook lesson in favour is approved, two ads use what worked. Limit: the plan is only as good as that rule.
- **Model lines are checked before they run.** The check looks at numbers against the brand facts and quotes, a list of banned phrases, exclamation marks, length and some signs of copied instructions. A line that fails gives way to a template line. Limit: these are simple text tests, so some bad lines get through.
- **One lucky ad does not become a lesson.** A lesson needs two ads on each side, a gap of 1.2 times either way, and each ad in the group on the same side of the others' median. Limit: with so few ads these are early reads, not statistics.
- **A person decides what is remembered.** The prompt's list of lessons and the planner take approved lessons only. Limit: the prompt also repeats the two best earlier lines, approved or not.
- **It still works without a model.** If no model answers, a template writer makes the batch and the log says so. Limit: its lines come from a short fixed list, sometimes with the rating added.

![The agent log with a prompt and the model's reply](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ad-creative-learning-loop/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> S[Express server]
  S --> P[Planner]
  P --> M[Model]
  M --> C[Brand check]
  C --> R[Hidden simulator]
  C -->|fails| T[Template writer]
  P -->|no model| T
  T --> R
  R --> L[Lesson finder]
  L --> H[Person approves]
  H --> P
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, built with esbuild |
| Server | Node 22, Express |
| Model | A chat completions endpoint set with `LLM_GATEWAY_URL`, sent no key |
| Storage | In memory |
| Tests | Node's test runner through tsx |

## Run it

Needs Node 22.

```bash
npm ci
npm test
npm run eval
npm run build
npm start
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to have a model write the lines.

## Technical details

- **Privacy:** the page makes a random id, keeps it in the browser and sends it with each call. The server holds that visitor's work in memory, and a restart clears it. With a model set, the server also sends the visitor's address to the model endpoint.
- **The simulator:** a hidden rate for each channel depends on the hook type and, on some channels, the footage or the text, with seeded noise. The planner and lesson code do not import those rates.
- **Data:** the same line with the same hook and footage, in the same round and channel, gets the same results.
- **Eval:** `npm run eval` compares five template batches per channel with and without approval.
- **Tests:** they cover the brand check, the lesson rules, the planner and the fallback to templates.
- **Not included:** no live ad account, no image or video scoring, no sign-in, no saved history.
