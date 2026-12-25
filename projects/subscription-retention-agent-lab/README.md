# Subscription retention agent lab

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://subscription-retention-agent-lab-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
![Node 22](https://img.shields.io/badge/Node_22-339933)

A subscription shop loses customers, and a discount for everybody wastes money. This app finds
who is likely to cancel, tries an offer for the likely cause against a group that gets nothing, and
ships the offer only if it pays for itself.

**Live demo: [subscription-retention-agent-lab-demo.tanglement.dev](https://subscription-retention-agent-lab-demo.tanglement.dev)**

The subscribers and the way they react are invented. The host sleeps when idle, so the first load can be slow.

![Experiment results with one tactic shipped and three rejected](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/subscription-retention-agent-lab/docs/main.webp)

## Try it

1. Press **Show the 8 riskiest subscribers**. Each row shows a risk score, the reasons behind it and the offer the agent proposes.
2. Press **Run the agent**. A table shows each offer that had a group to test, with its treated and held-out groups, the lift, a significance score, the net dollars per subscriber and "ship" or "reject" with the reason.
3. Set **Test budget (USD)** to 0 and run again. Each offer shown is rejected and nothing ships.
4. Pick a subscriber with the round button and press **Write the message (model)**. The note under the message says whether a model or the code wrote it.
5. Press **Try a planted bad draft**. You see the blocked text, the reasons, and the plain message that replaced it.

## What it does

| Part | What it does |
|---|---|
| Who is at risk, and why | Scores 3,000 subscribers and lists the reasons that raise each score |
| Let the agent test its proposals | Splits each group at random into two, measures who stayed and decides |
| What the subscriber sees | Shows the message and the skip and schedule buttons (they are a mock-up) |

## How the AI is kept honest

- **The model writes words only.** The offer and its number come from the code, and the model is told to state that offer. It plays no part in scoring or deciding.
- **A draft is checked before it is shown.** The check matches keywords and digits, requires at least 40 characters and blocks "cancel", "churn" and "risk score". It can be fooled: "do not skip" passes as a skip offer, and so does an added "free month".
- **The experiment decides, not the guess.** With a budget above zero, an offer ships when its lift over the held-out group scores at least 1.64, its cost fits the budget and the value kept exceeds the cost. Groups under 20 subscribers are skipped.
- **A wrong proposal can lose.** The simulated reactions come from a table that the proposal rules do not read. The table and the rules share the same signals, so this is a rehearsal, not evidence about real customers.

![A blocked draft with its reasons above the replacement message](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/subscription-retention-agent-lab/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  Page[Web page] --> Server[Node server]
  Server --> Data[Seeded subscribers and risk score]
  Data --> Propose[Proposal rules]
  Propose --> Test[Holdout experiment]
  Server --> Writer[Message writer]
  Writer --> Model[Model gateway, optional]
  Writer --> Check[Code check]
```

## Stack

| Layer | Choice |
|---|---|
| Language | TypeScript, run by Node 22 without a build step |
| Server | The Node `http` module, with no runtime packages |
| Page | One HTML file with plain script |
| Model | A chat completions gateway named by `LLM_GATEWAY_URL`, optional |
| Tests | The Node test runner |

## Run it

Needs Node 22.18 or newer.

```bash
npm install
npm run typecheck
npm test
npm start
```

Open http://localhost:8080. Set `PORT` to change the port. Without `LLM_GATEWAY_URL` the message is a fixed template and the page says no model is configured.

## Technical details

- **Data.** `src/data.ts` makes the subscribers from a seed, so the same seed gives the same table. The page uses seed 7.
- **Risk.** Two or more skipped orders, a late delivery, no opened email, joining on a discount code, or a skip on an interval of four weeks or less raise the score. A year of tenure lowers it. Subscribers at 25% or more count as at risk.
- **Money.** The value kept is the lift times the average price per order times three.
- **Four offers in the table.** The discount offer is proposed to subscribers with no other cause, and they do not score high enough to be at risk.
- **Budget.** Offers are judged in a fixed order. A test that fits the budget spends from it even when the offer is then rejected, so the order matters.
- **Limits.** The significance score is a two proportion z test, with no correction for testing several offers. The server answers one model request at a time.
- **Tests.** They cover repeatable runs, the zero budget, the z test, the planted draft and the HTTP routes.
- **Not included.** Real subscribers, sending any message, and changing an order.
