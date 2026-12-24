# Donation Match Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://donation-match-desk-ts.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A company with surplus food, clothes or soap needs a charity that can really take it: the
right kind of goods, near enough to arrive before they expire, and in good standing. This app
checks and ranks the charities, splits the load between them, and follows each shipment.

**Live demo: [donation-match-desk-ts.demo.tanglement.ai](https://donation-match-desk-ts.demo.tanglement.ai)**

All brands, charities and donations are invented.

![A donation of bagged salad with its ranked charities and the checks for each one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/donation-match-desk-ts/docs/main.webp)

## Try it

1. Under **1. Incoming donations**, click **Bagged salad and greens**. Charities that take fresh produce appear, best score first. Each has five checks written out, such as "1 day transit, 4 days to expiry".
2. Press **Explain** on the first charity. A short reason appears, followed by a note that says whether a model or the built-in text wrote it.
3. Press the button that starts with **3. Allocate**. A message says how many pounds were placed and how many are left. If another visitor has already placed this load, the button is greyed out; pick another donation.
4. In **4. Shipments**, press **Book truck**, **Mark picked up** and **Mark delivered** on one row. **Impact report** counts its pounds as delivered only after the last press.
5. In **Ask in plain words**, keep the question about Ohio and press **Search**. The page shows how it read the question, who read it, and up to 12 charities.

## What it does

| Part | What it does |
|---|---|
| Incoming donations | Lists eight loads with weight, origin, expiry date and pounds not yet placed |
| Matches | Shows the 12 best charities within 900 miles, with score and checks |
| Shipments | Moves each share from planned to booked, picked up and delivered |
| Impact report | Adds up delivered pounds, product value and charities reached |
| Ask in plain words | Turns a question into a filter on goods, state, cold storage and free capacity |

## How the AI is kept honest

- **The model does not choose who gets goods.** Five written rules decide who is eligible: tax status, verification date, cold storage, shelf life in transit and free capacity. Allocation skips a charity that fails one. The limit: the rules trust the stored records and do not look anything up.
- **A model reason with a new number is dropped.** The numbers in the reply are compared with the numbers in the checks. If one is not there, the page shows the checks themselves. The limit: only digits are compared, so a wrong word, or a number spelled out, gets through.
- **A question becomes a filter, not SQL.** The reply is reduced to four known fields. An unknown category or state is dropped, and the values go into a fixed query as parameters. The limit: a valid but wrong reading is still used, which is why the page prints the filter it applied.
- **The app works without a model.** If none is set, or it fails, keyword rules read the question and the page says so. The limit: the rules know a short word list and 15 states.

![The charities that can take a load of salad greens, each with its five checks](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/donation-match-desk-ts/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] -->|JSON| H[Node HTTP server]
  H --> R[Checks, score and allocation]
  R --> D[(SQLite in memory)]
  H -->|question or checks| M[Model gateway, optional]
  M --> V[Filter and number checks] --> H
```

## Stack

| Layer | Choice |
|---|---|
| Page | TypeScript, React 18, bundled with esbuild |
| Server | Node's own HTTP server, which runs the TypeScript files directly |
| Data | SQLite through `node:sqlite`, held in memory |
| AI | Optional gateway that takes chat completion requests, set with `LLM_GATEWAY_URL` |
| Tests | Node's test runner |

## Run it

Needs Node 22.18 or newer. No database to install.

```bash
npm install
npm test
npm run typecheck
npm run build:web   # builds the page
npm start           # http://localhost:8092
```

## Technical details

- **Score:** 0.4 for distance, 0.35 for how much of the load fits, 0.25 for people served, minus 0.25 for each failed check. Distance is a straight line over the globe, and transit time assumes 450 miles a day.
- **Allocation:** goes down the list of the 60 best charities. One press gives a charity at most 35% of what is unplaced, and no more than its free capacity this week.
- **Data:** 4,000 charities from a fixed seed and eight donations. Dates are set from the day the server starts, so the salad has four days left at each start.
- **Privacy:** there is no login. Visitors share one set of data, and it resets when the server restarts. With a gateway set, questions and check texts go to it, along with the visitor's network address.
- **Limits:** request bodies over 4 KB are refused. The search leaves out charities with revoked tax status, but not those whose verification has lapsed; the match list does check that.
- **Tests:** ten tests cover the rules, the share cap, the shipment order, the impact count, the filter checks, the fallback and the HTTP errors.
- **Not included:** real registry checks, carriers, road distance, or a way to cancel a shipment.
