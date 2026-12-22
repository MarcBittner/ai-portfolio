# wallet-rewards-squad-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://wallet-rewards-squad-desk-demo.tanglement.dev

![retention and activation targets above four reward experiments and the quarter roadmap](docs/screenshot.png)

An engineering manager runs two small squads that try to get new wallet users to make a first swap and to come back. Product, design and research all want something built, and there is not time for all of it. This page shows which reward experiments earned a place, what fits in the quarter, what does not, and whether each engineer gets to grow. All people, requests and traffic are invented.

## Try it

1. Press **Add a week of traffic** on *Season progress bar* three times. The card changes from **Keep running** to **Ship** and expected week 4 retention rises from 20.4% to 21.8%.
2. In the *Retention squad* table tick **Commit first** on *Rewards center redesign*. It becomes **Committed**, and the farming check and the weekly digest change to **Does not fit**.
3. Under *Engineers and their growth goals* set Marek's **Squad** to *Activation squad*. Both squad totals change and *Tier progress on the home screen* no longer fits.
4. Now set Lena's **Squad** to *Activation squad*. The move is refused: each squad keeps 2 to 4 engineers.
5. Under *What the team learned* press **Draft a research question** on *Seven-day streak bonus*. A question appears, with a line saying who wrote it.

## Why it is built this way

- The experiment decides how much a roadmap request is believed. A stopped reward cannot be planned, so a popular idea cannot outrank the evidence.
- A lift is not enough to ship. The streak bonus raised retention and is still stopped, because suspected farming rose with it.
- Exploration time comes off capacity before planning, so learning is a real line in the quarter and not leftover time.
- A language model only drafts research questions, and code accepts nothing but a single question without figures. The stakeholder update is written by code, so it cannot misstate the plan.

## Technical details

- TypeScript throughout. React 18 built with Vite; a Node 22 HTTP server with no runtime dependencies.
- The server keeps no state. The browser sends its choices and gets the whole quarter back (`POST /api/desk`), so visitors cannot disturb each other.
- Experiment calls use a two proportion z test and a sample size for 80% power. Priority is lift times confidence divided by engineer-weeks, filled greedily per squad.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, or when a reply fails the check, a question written in advance is shown.
- Tests (Vitest) cover the experiment calls, capacity and squad limits, input filtering and the question check.
- Not included: sign-in, saved plans, real analytics feeds.

```sh
npm ci && npm run build && PORT=8080 npm start
```
