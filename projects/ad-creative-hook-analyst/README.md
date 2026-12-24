# Ad creative hook analyst

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://ad-creative-hook-analyst.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![GraphQL](https://img.shields.io/badge/GraphQL-E10098?logo=graphql&logoColor=white)](https://graphql.org/)

A team that runs ads wants to know which opening lines make money. This app tags the kind
of opening each ad uses, works out which kinds are winning, and proposes rules for the
team that a person approves or rejects.

**Live demo: [ad-creative-hook-analyst.demo.tanglement.ai](https://ad-creative-hook-analyst.demo.tanglement.ai)**

The data is 38 invented ads for a made-up drink brand.

![Opening styles with their verdicts and returns](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ad-creative-hook-analyst/docs/main.webp)

## Try it

1. Press a hook name in the first table to see its ads and the words that earned the tag.
2. Press **Explain the winners**. Code writes the summary, and a model may add advice.
3. Press **Try to slip in a made-up number** to see a planted draft blocked.
4. Under the third heading, press **Tag it** on the sample line, or type your own first.
5. Press **Approve** on a proposed rule. With a model set up, it is sent to the model the next time you ask why.

## What it does

| Part | What it does |
|---|---|
| What is winning | Each kind of opening with its verdict, return, rates, ads and spend |
| Ask the strategist | A summary from code, advice from a model and the planted number test |
| Check a new opening line | The kind of opening and how such ads have done |
| Team playbook | Proposed rules with approve and reject |
| How well the tagger does | Rules scored on labelled lines: right, wrong and left unclear |

## How the AI is kept honest

- **Rules tag first.** Written patterns tag a line, and only a line that matches none goes to a model. Its reply counts if it contains exactly one kind's internal name, such as `social_proof`. A rule or a reply can still give the wrong kind.
- **Code computes the verdicts.** It resamples whole ads, and winning means the 90 percent range of the lead over other ads is above zero. Under 4 ads or $2,000 of spend there is no call.
- **A rule waits for approval.** Only approved rules go into the model's prompt. Approvals are held in memory and are lost when the page is reloaded.

![A planted draft with a made-up number, blocked](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/ad-creative-hook-analyst/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|GraphQL| S[Express server]
  S --> T[Tagger rules]
  T -->|unmatched typed line| M[Model gateway]
  S --> A[Statistics]
  S -->|advice| M
  M --> C[Text check]
  S --> P[Playbook in memory]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript on Node 22, Express, GraphQL through graphql-http |
| Page | React 18, bundled with esbuild |
| Model | A chat endpoint set by `LLM_GATEWAY_URL`, or none |
| Tests | Node's test runner through tsx |

## Run it

Needs Node 22.

```bash
npm ci
npm test
npm run eval
npm run build
npm start    # http://localhost:8080
```

## Technical details

- **Without a model:** the summary is written by code, and unmatched lines stay unclear.
- **Evaluation:** 24 lines written by the same author as the rules. It catches regressions and does not measure accuracy on real ads.
- **Return:** revenue divided by spend for each kind of opening.
- **Limits:** no real ad account or video, and only the opening line is read. A typed line is at most 200 characters.
