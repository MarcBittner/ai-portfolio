# report-tieout-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://report-tieout-desk-demo.tanglement.dev

![a bookings dashboard total that does not match NetSuite, with the difference broken into five reasons](docs/screenshot.png)

A sales and finance team sees one bookings figure on the Power BI dashboard and a different one in NetSuite, and nobody trusts either. This desk breaks the difference into named reasons with the records behind each, separates mistakes in the report from real business timing, and blocks publishing until the report logic is right. All accounts and figures are invented.

## Try it

1. On **Tie-out**, read **Power BI Bookings**, **NetSuite sales orders** and **Difference**. The red message says **Do not publish**.
2. Click **Entered twice in Salesforce** to see the two copied opportunities.
3. Tick **Leave out test accounts**, **Month by Pacific close date** and **Count each NetSuite order once**. The message turns green, and the DAX and SQL below change with each tick.
4. Press **Draft note with AI** for a short note to the business partner. Nothing is sent.
5. Open **Access test**, press **Run access test** for a **Pass**, then untick **Apply the role filter** and press it again for a **Fail**.

**Metric dictionary** shows three existing reports that all say "Bookings" and give three numbers, and the agreed definition of each metric.

## Why it is built this way

- Every cent of the difference must land in a named reason. A test checks that nothing is left unexplained under any combination of rules.
- Report faults and business timing are kept apart. A duplicate blocks publishing; an order not yet entered does not, but it is listed with an owner.
- The access test compares what a user sees with a total worked out separately for their region, so a missing filter fails.
- A language model may write the note, and code checks every dollar figure in it. A rejected draft, or no model, gives a plain template and the screen says which.

## Technical details

- Python 3.11, FastAPI, SQLite in memory holding a small star schema (two dimensions, opportunities, orders, payments). Plain HTML and JavaScript.
- The numbers on screen are computed by SQL. The DAX shown next to it says the same thing but is not executed here.
- `model/definition/` holds the semantic model in Power BI's TMDL text format: tables, relationships, DAX measures, a Power Query step for the Pacific date and duplicate flag, and a row-level security role. It has not been opened in Power BI Desktop.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it the template is used.
- Tests (pytest): the gap is fully explained, publish blocking, the three differing reports, the row filter passing and failing, note checking, and the API.
- Not included: sign-in, live connections to the source systems, scheduled refresh, gateways.

```sh
docker build -t report-tieout-desk . && docker run -p 8080:8080 report-tieout-desk
```
