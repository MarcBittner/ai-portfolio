# claim-payment-error-finder

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://claim-payment-error-finder-demo.tanglement.dev

![pre-pay review queue ranked by money at risk](docs/screenshot.png)

A health plan pays thousands of claims that were billed wrong: twice, with too many units, at a higher level than the visit, or above the contract price. Getting the money back afterwards is slow, and outside firms keep a share of it. This demo ranks the claims still waiting to be paid by the money at risk, says why, and shows what checking them first would have saved. All members, providers and claims are invented.

## Try it

1. Open the page. **Pre-pay queue** shows December's claims, and what 200 reviews would stop with the model ($33,544) and with payment edits alone ($26,198).
2. Tick **Only claims no payment edit caught**. Level 5 office visits remain. Select the first one: the model flags it because of how often that provider bills level 5.
3. Press **Hold payment**, then **Draft provider notice**. The fourth card counts what you held, and a notice appears that is not sent.
4. Press **Model check**. On October and November, which the model never saw, it stops $57,190 against $44,927 for the edits alone.
5. Press **Recovery leakage**. It shows the fees paid to recovery firms and the money never recovered, by kind of error.

## Why it is built this way

- Payment edits are plain SQL that anyone can read and run. The model is there for patterns no single rule catches, such as a provider billing every visit one level up.
- The queue is ordered by risk times amount and cut at what the team can review, because reviewer time is the limit. The cost of a review shows where more reviewing stops paying.
- The model learns from January to September and is scored on later months. Provider history only counts audits from earlier months, so the score does not borrow from the future.
- A language model may word the provider notice. Code checks the claim number, the dollar amount and that nothing accuses the provider. If the check fails, standard wording is shown and the page says why.

## Technical details

- Python 3.11, FastAPI (`/docs`), SQLite, scikit-learn gradient boosted trees. One page of plain JavaScript.
- About 41,000 invented claims and the model are built into the container image, so it starts at once. Decisions are kept in memory, shared by visitors and cleared on restart.
- The reason shown for a claim is how far its score would fall if that one input looked ordinary.
- The **SQL** tab runs your own query. It can only read, stops long queries and shows 100 rows. December's answers are not in the database.
- Tests (pytest, run in CI): the model beats the edits on unseen months, the query box cannot write, leakage totals add up, bad notice drafts are rejected.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the standard wording is used.
- Not included: real claim formats, diagnosis codes, sign-in, model monitoring. Scores on invented data say nothing about real claims.

```sh
docker build -t claim-payment-error-finder . && docker run -p 8080:8080 claim-payment-error-finder
```
