# Retail client report sign-off desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://retail-report-signoff-desk-demo.tanglement.dev

![a client report blocked because one sales figure does not match the retailer total](docs/screenshot.png)

An agency that reports Amazon, Target and Walmart results to brands is selling its numbers. One double-counted file or one loosely defined metric costs trust. This desk checks every figure on a client report against the retailer's own total, says why a figure is off, and will not let the client see the report until it ties out and a second person signs it. A second screen orders the next data builds by cost and worth. Every brand and figure is invented.

## Try it
1. On **Client reports**, press **Run tie-out checks** for Northfield Snacks. One sales figure turns red: the tile sums ordered sales, not shipped sales.
2. Press **Use certified datasets**, then **Run tie-out checks** again. The report reads `staged`.
3. Press **Draft from certified figures**, type ` Sales rose 40%.` at the end of the summary and press **Sign off**. It is refused because the person who built the report is selected. Choose **Sam (second reviewer)** in **Reviewer** and press **Sign off** again. Now 40% is named as a number that is not on the report.
4. Delete that sentence, press **Sign off**, then **Publish to client**. The **Client view** tab now shows the report with the reviewer's name.
5. Open **Build roadmap**, set **Growth goal** to **Win work** and press **Build the plan**. You see the order, cost, yearly worth and payback of each build, and a one paragraph investment case.

Also try **Open** on Harbor Pet Co (a file sent twice) and Brightleaf Home (a late feed, fixed by **Reload late feed**). **Reset data** starts over.

## Why it is built this way
- Each metric has one definition and one certified query. A dashboard tile with its own SQL is where numbers drift.
- The check compares with the retailer's total, not with our own tables, so a bad load cannot confirm itself.
- Any change to a figure or the summary drops the sign-off. An approval covers only what the reviewer saw.
- A model may write the summary, but code checks every dollar amount and percentage in it.

## Technical details
- Python 3.11, FastAPI, DuckDB in memory as a stand-in for a cloud warehouse, one static page.
- Raw load tables, certified views that keep the newest row, and a control total per brand, retailer and metric.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the summary comes from a written template.
- Tests (pytest) cover the three seeded faults, the release gate, the number check, roadmap dependencies and the API.
- Not included: sign-in, real retailer connections, scheduled loads. State is shared by everyone on the page and clears on restart.

```sh
docker build -t retail-report-signoff-desk . && docker run -p 8080:8080 retail-report-signoff-desk
```
