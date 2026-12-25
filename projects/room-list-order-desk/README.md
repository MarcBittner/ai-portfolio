# Turn a room list into material orders

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://room-list-order-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![Node.js](https://img.shields.io/badge/Node.js-22-339933?logo=nodedotjs&logoColor=white)
![Express](https://img.shields.io/badge/Express-000000?logo=express&logoColor=white)

Someone fitting out a kitchen writes a list like "3 pendant lights 12in". Each line has to
become a real product and a purchase order. This demo matches the list, asks a person about
doubtful lines and keeps the orders going when a supplier fails.

**Live demo: [room-list-order-desk.demo.tanglement.ai](https://room-list-order-desk.demo.tanglement.ai)**

All suppliers, products and prices are invented.

![A room list matched to products](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/room-list-order-desk/docs/main.webp)

## Try it

1. The page opens on a ten-line list: 8 matched, 2 waiting for a person.
2. On the pendant lights, press **Ask the model**, check the suggestion, then press **Use this**.
3. Press **Build purchase orders**, then **Run nightly price job**. Three bad rows are quarantined and one order is held. Press **Approve new total**, then **Run the same night again**, which changes nothing.
4. Press **Send orders**, then **Advance time** until one order shows dead letter. Another order gets through after a lost reply.
5. Press **Supplier is back: replay**, then **Run the labelled test set**.

## What it does

| Part | What it does |
|---|---|
| Room list | A text box, one item per line, and **Match to catalog** |
| Matches | Each line as matched, review or no match, with the reason |
| Orders | One purchase order per supplier with its history |
| Matching accuracy | Results on a labelled set |

## How the AI is kept honest

A model can suggest a product for a line in review. Matching itself uses no model.

- **The model picks from the shortlist.** It sees at most five products. Limit: the letter can still be the wrong item.
- **A person confirms the pick.** The suggestion is preselected, and nothing applies it until someone presses **Use this**. Limit: the person can choose a product that lacks a property the line named.
- **A match needs one product to fit the listed words.** The words are a list in the code. Limit: pink floor tile can match gray.
- **An accepted order is not placed twice.** A repeat send with the same key gets the first reference. Limit: the supplier is simulated and remembers that key.
- **A dearer unsent order waits.** It is held when its total rises more than 5% above the approved one. Limit: a sent order keeps its old price.

![Orders after retries and a dead letter](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/room-list-order-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  P[Web page] --> S[Express server]
  S --> R[Search and matching]
  S -.on request.-> M[Model endpoint]
  S --> O[Order workflow]
  N[Nightly price job] --> O
  O --> A[Simulated supplier]
```

## Stack

| Layer | Choice |
|---|---|
| App | TypeScript on Node 22, Express |
| Page | One HTML file with an inline script |
| State | In memory, per page load |
| AI | A call, when configured, to a `/v1/chat/completions` endpoint |
| Tests | The Node test runner |

## Run it

Needs Node 22 or later.

```bash
cd projects/room-list-order-desk
npm ci
npm test
npm run eval
npm start   # http://localhost:8080
```

To use a model, set `LLM_GATEWAY_URL` before `npm start`.

## Technical details

- **Matching:** quantities and units are read by pattern. Tile gets 10% cutting waste and wood flooring 8%, rounded up to whole packs.
- **Retries:** waits of 30, 60 and 120 seconds of simulated time, then dead letter after the fourth attempt.
- **Price job:** unknown products, prices of zero or less and moves over 40% are quarantined. Each press of **Run nightly price job** is a new night.
- **Privacy:** pressing **Ask the model** sends the room, the line, product names and the visitor's address to the endpoint.
- **Limits:** no more than 40 lines are matched, each cut to 200 characters. A restart clears everything.
- **Tests:** 7 tests. The eval has 26 lines written alongside the rules, so it does not estimate accuracy on new lists.
- **Not included:** real suppliers, payment, or a database.
