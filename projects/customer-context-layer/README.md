# customer-context-layer

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://customer-context-layer-demo.tanglement.dev

![customer context layer screen](docs/screenshot.png)

A marketing team keeps the same shopper in its CRM, email platform, order system and web tracker, under different addresses and ids. An AI agent asked "who can we email?" then gets a wrong answer. This demo joins those records into one person, shows a data steward the doubtful matches, and gives the agent only governed terms and masked contact details. The retailer and all its data are invented.

## Try it

1. Press **High value and reachable**. The raw source tables answer 0, because consent and order value never sit on the same record. The resolved layer answers with a count, and the SQL is shown.
2. In **Identity review**, find the row **Priya Castellano** with score 0.820 and press **Approve**. **Resolved people** falls by one and **True links found** rises.
3. In the same table, press **Approve** on the row with `thomas.jr0@mail.example.net`, a child with a parent's name and postcode. One profile now mixes two people and **Links that are right** drops below 100%. Press **Reset sample data**.
4. Under **Context pack an agent receives**, press the first name. You see masked contact details, the consent rule and the evidence for every join.
5. Under **Sync an audience to the CRM (dry run)**, press **Preview sync**. People without consent are held back, and nothing is sent.

## Why it is built this way

- Identity is a bridge table from source record to person, built in dbt. Source rows are never edited, so a wrong merge can be undone.
- A shared email or phone joins records outright. A name and postcode match is only a score, and a contact with two competing profiles always waits for a person. A device with two logins joins nobody.
- The agent picks names from a semantic layer and never writes SQL. A model's choice is used only if it matches the words in the question; otherwise a keyword planner answers, and the screen says which one did.
- Consent comes from the latest record. No record means do not contact.

## Technical details

- dbt on DuckDB, in three layers: bronze seeds, silver (cleaning, nested JSON events, match scoring) and gold (bridge by recursive SQL, one row per person). DuckDB stands in for a cloud warehouse.
- Python, FastAPI (`/docs`), one static page.
- The image runs `dbt build`, tests included, then serves a copy of the warehouse. Visitors share it, and it resets on restart.
- Tests: pytest runs the real dbt build, then checks merging, review, the shared-device rule, refusals, masking and consent holds.
- Match quality is measured against an answer key that no matching model reads.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the keyword planner is used.
- Not included: sign-in, real CRM or warehouse connections, access rules enforced inside the warehouse.

```sh
docker build -t customer-context-layer . && docker run -p 8080:8080 customer-context-layer
```
