# shift-dispatch-fill-rate-lab

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://shift-dispatch-fill-rate-lab-demo.tanglement.dev

![fill rate against the baseline, technical review and decision log](docs/screenshot.png)

A marketplace for hourly work sells one shift at a time. Each shift needs a worker who says yes and then turns up. This demo simulates one day with 400 workers and 260 shifts, lets you tune how offers are sent, and only lets a change go live if it passes a review. Workers and shifts are invented.

## Try it
1. Press **Run experiment** with the starting values. The fill rate is compared with offering each shift to the six nearest workers at once: 72.3% against 64.2%.
2. Read **Technical review**. Four guardrails pass, and the page reads "Ready to ship".
3. Press **Promote to production**. The live configuration changes and the decision is logged.
4. Set **Offer cap per worker per day** to 12 and **Workers offered per wave** to 8, press **Run experiment**, then **Promote to production**. It is rejected, and the log records which guardrails failed.

## Why it is built this way
- Offers go in small waves to the workers most likely to accept and show up, which covers more shifts with fewer offers.
- Offers per worker are capped, because each recent offer makes a worker less likely to accept the next.
- A higher fill rate can hide more no-shows or more notifications, so promotion goes through explicit guardrails, including an average over eight other simulated markets.

## Technical details
- Node.js 22, ES modules, no runtime dependencies.
- A worker's answer is a fixed function of the seed, shift and worker, so baseline and experiment face the same behaviour. The numbers compare methods inside this model only.
- Experiments, decisions and the live configuration are held in memory and shared by all visitors.
- Tests: `node --test` covers repeatable runs, the offer cap, the baseline comparison, the review and the API.
- Not included: React, a mobile app, MongoDB, real worker data.

```sh
docker build -t shift-dispatch-fill-rate-lab . && docker run -p 8080:8080 shift-dispatch-fill-rate-lab
```
