# location-campaign-workspace

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://location-campaign-workspace-demo.tanglement.dev

![store foot traffic counted four ways, with one shared visit rule selected](docs/screenshot.png)

A restaurant marketer wants to know whether a campaign brought people into the stores. When places, audiences, campaigns and measurement live in separate tools, each one counts a "visit" its own way and the answers do not match. This workspace puts all four on one place list and one visit rule, and it will not claim a lift the numbers cannot support. All the data is invented.

## Try it
1. Under **1. Places and foot traffic**, press **Old insights tool**. The store table changes and the card reads 36,481 visits, 58% above the shared rule. Press **This workspace** to go back to 23,019.
2. Under **2. Build an audience from visits**, read **4,558 devices match**. Change **At least this many visits** to 2 and it reads 2,464. Change it back to 1 and press **Save audience**.
3. Under **3. Run a campaign and measure visit lift**, press **Run campaign**. You see the visit rate with and without the ad, the 95% range of the difference, and the cost of each extra visitor.
4. Change **Budget, USD** to 100 and press **Run campaign** again. It says **No clear lift. Do not report one.** and withholds the cost.
5. Under **Ask a question about visits**, press **Ask** and open **Query that ran**. Then press the example **What will sales be next month?** and **Ask**: it answers **Not answered** and runs no query.

## Why it is built this way
- The visit rule is written once, in `src/server/visits.ts`, and places, audiences and measurement all read through it. Two screens cannot disagree about what a visit is.
- Every campaign keeps a holdout group that is not shown the ad. Lift is the difference between the two groups, so people who would have come anyway are not credited to the campaign.
- Below 100 devices in either group, or when the range includes zero, there is no cost per visitor. A confident wrong number costs more than a blank.
- Plain rules answer the questions they can read. A language model is asked only about a visit question whose places the rules cannot name, its reply is checked against a schema and the real place list, and the screen says the model wrote the query.

## Technical details
- TypeScript throughout. React 18 built with Vite, a Fastify REST API, zod for input checks, shared types between the two.
- SQLite (in memory) with parameterised queries. It is filled from a fixed seed at start, so everyone sees the same stores and audiences; saved audiences reset on restart.
- Campaign response is simulated. There is no ad delivery behind this demo.
- Tests (Vitest) cover the four visit rules, audience filters, the holdout split, when a lift or cost is withheld, input rejection, and what the model may and may not answer.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it only the plain rules answer.
- Not included: sign-in, separate customer accounts, real location data, maps, a cloud data pipeline.

```sh
npm ci && npm run build && npm start   # http://localhost:8080
```
