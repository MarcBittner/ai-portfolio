# Finding Proof Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://finding-proof-gate.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-strict-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

A language model testing a web application will report weaknesses that are not there. This tool files a
finding only after code has replayed it and seen the effect.

**Live demo: [finding-proof-gate.demo.tanglement.ai](https://finding-proof-gate.demo.tanglement.ai)**

The shop under test, its people and every figure are made up, and nothing is sent to any real system.

## Try it

A tour on the page leads through these steps.

1. **One finding:** pick an endpoint and press **Run the gate**. Every step is listed under the verdict.
2. Make the first reply fail (cut off, chat, too slow, or a DELETE request) and run again.
3. Tick **fixed** on a weak endpoint: the same claim no longer replays.
4. **Experiment:** the same replies judged three ways, with false alarms, missed weaknesses and precision.
5. Choose **Me** and write your own report.

## How it works

- **Orchestration** (`engine/orchestrator.ts`): ask, check the shape, retry with the reason, stop a late call, guard the scope, replay twice.
- **Proof** (`engine/gate.ts`): each replay plants fresh secrets. Another shopper's record, a private file, an unescaped tag or a redirect to a marker host must appear. The model's wording counts for nothing.
- **Evaluation** (`engine/evaluate.ts`): seeded runs, injected faults and a 95 % interval. The answer key sits in `engine/target.ts` and only the scoring reads it.
- **Models:** a scripted agent that claims a weakness everywhere, or a live model asked through a gateway. A live reply goes through the same checks.

## Limits

Four classes of weakness against a shop held in memory. A replay shows that an effect happens; it does not
judge how much it matters. The experiment uses the scripted agent, so its figures say how the gates treat
those replies, not how often a real model is wrong.

## Run it

Needs Node 22 and Python 3.11.

```bash
cd projects/finding-proof-gate
npm install && npm run typecheck && npm run build && npm test
python3 server.py   # http://localhost:8080
```
