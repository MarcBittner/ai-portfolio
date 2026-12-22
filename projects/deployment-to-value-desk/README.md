# deployment-to-value-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://deployment-to-value-desk-demo.tanglement.dev

![delivery desk: launch forecast, confidence, consumption and the blockers waiting for a decision](docs/screenshot.png)

The person who delivers a large AI rollout has to say whether it will launch on the promised week, whether people will use it, and what that is worth. This desk answers from one plan shared by the customer, the vendor and a partner, shows what each blocker decision costs, and drafts the review for the customer's executives. The insurer, the people and every figure are invented.

## Try it

1. Read the four cards: launch is forecast for **Week 18** against week 14, and three blockers wait for a decision.
2. Press **Launch with claim notes only, attachments later**, **Sync claim data nightly instead of live** and **Sponsor frees 2 hours a week for each lead**. Launch returns to **Week 14**, but first-year consumption is **$238,000**.
3. Under *Launch readiness* press **Record as met** on the three open gates, then **Add pilot week 4** further down, then **Request go decision**. The answer is **Go**.
4. Now press **Add a second reviewer from the partner** and **Partner builds a read cache**. Launch moves to **Week 15** and consumption rises to **$302,000**: here one week late is worth more than cut scope.
5. Press **Draft delivery review**. The text says who wrote it, a model or the code, and what was checked.

## Why it is built this way

- Dates come from the dependencies between milestones, so a decision moves the launch only when it touches the path that sets it.
- Every trade-off carries a cost in weeks and in the share of work the tool can reach, so keeping the date is never shown as free.
- The go decision is a rule: date held, every blocker decided, every gate met. The adoption gate reads the pilot numbers and cannot be ticked by hand.
- A language model may word the review, and code checks it: no number that is not in the plan, the launch week stated, each open decision owner named. A failed draft gives the plain summary.

## Technical details

- Python 3.11, FastAPI REST API (`/docs`), a small page in plain JavaScript, no build step.
- `program.py` holds the invented programme, `engine.py` the schedule, confidence, consumption and go rules, `review.py` the draft and its checks.
- No database. The browser tab holds your decisions and sends them with each request.
- Consumption forecast: $9,000 a week at full use, ramping over 8 weeks after launch, to week 52, scaled by the share of work the chosen scope reaches.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the plain summary is used.
- Tests (pytest) cover the critical path, each blocker's effect, the go rule, the review checks and the API.
- Not included: sign-in, editing the plan, saved history, live usage feeds.

```sh
docker build -t deployment-to-value-desk . && docker run -p 127.0.0.1:8080:8080 deployment-to-value-desk
```
