# Agent harness design studio

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://agent-harness-design-studio-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)](https://expressjs.com/)

Teams that put an AI agent in front of customers need to decide when it acts alone and
when a person steps in. This app lets you change those settings, see the flow redraw, score
the result on sample conversations and check screens against a shared design library.

**Live demo: [agent-harness-design-studio-demo.tanglement.dev](https://agent-harness-design-studio-demo.tanglement.dev)**

The customers, orders and screens are invented.

![The agent flow and the steering controls](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-harness-design-studio/docs/main.webp)

## Try it

1. On **Configure & steer**, press **Autonomous**. A warning appears in the flow, and the change is listed under **Pending change**. Press **Save version**.
2. Open **Evaluate** and press **Run eval**. The score reads 17 of 24 checks, with a suggested change below.
3. Press **Apply suggested steering change**. The score reads 24 of 24, and a new version is saved.
4. Open **Prototype & review**. Press **Escalation review queue**, then **Build prototype**.
5. Press **Run library review** on the sample screen, then **Fix with library components**. Compliance goes from 10 to 100.

## Screens

| Screen | What it does |
|---|---|
| Configure & steer | Autonomy, escalation line, tone, channels, tools and checks, with the flow and version history |
| Evaluate | Scores sample conversations, suggests a change and records a person's pass or fail |
| Design library | Color, spacing and type values, components and patterns |
| Prototype & review | Builds a prototype outline from a brief and reviews a sample screen |

## Why it is built this way

- **Scoring is done by fixed rules, not a model.** Resolution, escalation, policy and tone are checked on six scripted conversations. Limit: their confidence numbers and replies are written in advance, so this tests the settings, not an agent.
- **A suggested change is scored before you see it.** The projected count comes from the same checks. Limit: it only tries the changes the code knows about, so it may not reach a full score.
- **The shipped server calls no model.** **Suggest copy with model** returns rule-written text. Limit: the code for a model call is there but the server does not connect it, although the page can say a model gateway is connected.
- **Review findings name a rule and a fix.** The checks look for unknown components, off-palette colors, off-scale sizes, low contrast, missing focus rings, unlabelled status and missing screen states. Limit: the fix only marks loading, empty and error states as done. It does not build them.

![The sample screen after its findings were fixed](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/agent-harness-design-studio/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> S[Express server]
  S --> F[Flow and config rules]
  S --> E[Eval rules]
  S --> L[Design library and review]
  S --> P[Prototype composer]
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, built with esbuild |
| Server | Express |
| Storage | None. Versions and reviewer marks live in the page |
| Tests | Node's test runner through tsx, plus an eval script |

## Run it

Needs Node 20 or newer.

```bash
npm ci
npm test
npm run eval
npm run build
npm start
```

Then open http://localhost:8080.

## Technical details

- **Settings:** the server replaces unknown values with the defaults and keeps the escalation line between 40 and 90 percent.
- **Versions:** reloading the page loses saved versions and reviewer marks.
- **Privacy:** there is no sign-in, and the server keeps none of what you send.
- **Review input:** the page reviews one built-in sample screen. The review endpoint also accepts a screen of your own.
- **Tests:** they cover the flow rules, scoring, suggestions, the design library checks and the rule-written copy.
- **Not included:** no live agent, no real customer channel and no saved data.
