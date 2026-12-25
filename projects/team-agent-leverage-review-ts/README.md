# Is the coding agent saving your team time?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://team-agent-leverage-review-ts.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
![Node 22](https://img.shields.io/badge/Node_22-339933)
![Vue](https://img.shields.io/badge/Vue-42B883)
![Vite 6](https://img.shields.io/badge/Vite_6-646CFF)

Engineers say their coding agent saves them time, and a lead has to plan around that. This
weekly review compares each engineer's estimate with their pull requests, counting the fixes
that follow, and prepares a short brief for the next one-to-one meeting.

**Live demo: [open the weekly review](https://team-agent-leverage-review-ts.demo.tanglement.ai)**

The team of seven, their twelve weeks of work and their estimates are invented.

![Team table comparing claimed and measured time saved](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/team-agent-leverage-review-ts/docs/main.webp)

## Try it

1. **1. Team** lists each estimate beside the measurement. Dana says 40% and measures -8%, flagged "claim not supported". Two engineers get no verdict.
2. Click the Dana row. A dot plot shows that engineer's pull requests by week, with follow-up fix time in red, above a brief written by code.
3. Press **Try to break the checks**. Five sample replies run through the checks: one is accepted and four are rejected, each with its reason.
4. Press **Write with the model**. A model rewords the brief. A note says whether the wording came from a model or from the code.
5. Open **3. Eval** to see how often the measurement finds the effect that was planted in the data, class by class.

## Screens

| Screen | What it does |
|---|---|
| Team | Estimates beside measurements and verdicts |
| One engineer | Medians and rates where there is enough data, the dot plot, the brief and the two buttons |
| Eval | Correct calls per planted class over ten generated teams |

## How the AI is kept honest

- **Code decides, the model rewords.** Verdicts and numbers are computed before the model is asked. A reply that is not usable falls back to the brief written by code.
- **Replies are checked by pattern, not by meaning.** A reply citing another engineer's pull request, written as PR- and its number, is rejected. A reply can still call -8% an improvement.
- **Some saving words are blocked.** With a verdict of no change, words such as saves or faster reject the reply. Other wording, such as "boost", gets through.
- **Thin data gives no verdict.** With fewer than six pull requests in either the assisted or the plain group, the app says so and does not call the model.
- **The measurement can be wrong.** It compares median hours to merge plus fix time, with a resampled 95% interval. The Eval screen shows the misses as well as the hits.

![Sample replies accepted or rejected by the checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/team-agent-leverage-review-ts/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Page[Vue page] --> Server[Node server]
  Server --> Data[Seeded pull requests]
  Data --> Measure[Measurement]
  Measure --> Brief[Brief written by code]
  Brief --> Model[Model gateway, optional]
  Model --> Check[Number and id checks]
  Check --> Page
  Server --> Eval[Eval over ten teams]
```

## Stack

| Layer | Choice |
|---|---|
| Language | TypeScript |
| Server | The Node `http` module |
| Page | Vue, built with Vite |
| Model | A chat completions gateway named by `LLM_GATEWAY_URL`, optional |
| Tests | The Node test runner |

## Run it

Needs Node 22.

```bash
npm ci
npm test
npm run build
npm start
```

Open http://localhost:8080. Set `PORT` to change the port. Without `LLM_GATEWAY_URL` the brief stays as the code wrote it.

## Technical details

- **Data.** `src/data.ts` builds the team from a fixed seed and plants time gained, extra rework or fewer tests for some engineers and nothing for others. One pull request title carries an instruction aimed at the model.
- **Verdicts.** The work saves time when the whole interval for time plus fixes shows a saving. It is rework offset when merging alone is clearly faster but that total is not. Otherwise it is no change.
- **Eval.** A pass mark for each class is set in `src/evalrun.ts`. Some classes pass with little room, and the data and the pass marks were written together.
- **Privacy.** For the model wording, the engineer's invented name, the brief and the titles of its cited pull requests are sent to the gateway.
- **Limits.** Time to merge is a weak stand-in for effort,. Do not use a verdict like this to judge a real person.
- **Tests.** They cover the planted verdicts, the reply checks, the fallbacks and the eval gate.
- **Not included.** Real repositories, sign-in, storage and sending the brief to anyone.
