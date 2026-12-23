# offer-search-experiment-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://offer-search-experiment-desk-demo.tanglement.dev

![shopping search and experiment screen](docs/screenshot.png)

A shopping team earns money when a shopper finds an offer, clicks through to the store and buys. This demo lets the team try a new way of ranking offers, follow each click to a paid order, and decide whether the new ranking should ship. All offers, stores, shoppers and results are invented.

## Try it

1. Press **Reset sample data**. In **Search offers** type `thermos` and pick **A: keyword only**. You see *No offers match "thermos"*.
2. Pick **B: hybrid + personal**. The insulated travel mug appears, although the word "thermos" is not in its title or description.
3. Press **Go to store**, then **Complete purchase**. The order is credited to your click and you see the cashback earned.
4. Under **Affiliate attribution**, press **Send same order again**, then **Send an order 9 days late**. They show as *duplicate* and *expired*.
5. Press **Send 1000 shoppers per arm** four times. The answer stays **Keep running** until the planned 4000 are in, then reads **Ship B**.

## Why it is built this way

- Ranking mixes two signals. Keyword match (BM25) is precise; a meaning vector, learned from offer text and from what shoppers bought after searching, finds offers that use other words.
- Personal history only reorders offers that already match, so a runner searching for coffee is not shown shoes.
- The test waits for its planned number of shoppers before it can say ship. Stopping at the first good reading inflates false wins.
- The order id is checked once and must arrive within 7 days, because stores retry their reports.

## Technical details

- TypeScript throughout. A Node HTTP server, a React page, and a shopper screen written with React Native components and drawn in the browser by react-native-web.
- Search, the experiment maths and the attribution ledger are plain modules in `src/core`. State is in memory, resets on restart and is shared by visitors.
- Simulated shoppers click according to 16 hand-graded searches, not the ranker's own scores. Those searches were written together with the sample search log, so the size of B's gain shows how the method works and says nothing about real traffic.
- The significance test is a two-proportion z test.
- Tests (Vitest): ranking, personalization, attribution rules, the ship decision and the API.
- Not included: a native iOS or Android build, OpenSearch, SageMaker or a trained model, a database, sign-in.

```sh
docker build -t offer-search-experiment-desk . && docker run -p 8080:8080 offer-search-experiment-desk
```
