# grc-engagement-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://grc-engagement-desk-demo.tanglement.dev

![client portfolio and analyst pod](docs/screenshot.png)

A compliance manager looks after several client companies at once, each working toward an audit, with a small team of analysts doing the work. This screen says which client will miss its date, what is blocking it, who is carrying it, and what to tell the client. All clients, analysts and results are invented.

## Try it

1. Press **Reset sample data**, then click the **Cedar Health** row. It is marked **will miss**, and the table below shows each failing, missing or out of date control with its clause numbers.
2. In **Assigned analyst**, choose **Amara**. Cedar Health changes from **will miss** to **at risk**, because Amara has less work queued ahead of it.
3. Click **Lumen Freight**, then **Sign off audit readiness**. It is refused and names the two open controls.
4. Press **Draft client update** to read the same two gaps as business risks.
5. Press **Record fix and re-collect** on both rows, then **Sign off audit readiness** again. Lumen Freight is marked **signed off**.

## Why it is built this way

- **One control, many frameworks.** Multi-factor sign-in is tested once and counts for SOC 2, ISO 27001, HIPAA and PCI DSS, so the team does not collect the same proof four times.
- **No evidence means not ready.** A check that never ran, or ran too long ago, is a gap. It cannot be skipped or signed off.
- **The date is a queue, not a percentage.** Each analyst clears clients in audit date order, so one overloaded person shows up as a specific client missing a specific date.
- **No language model.** Status, dates and the client update come from fixed rules, so the manager can defend every line.

## Technical details

- Python 3.11, FastAPI, one HTML page with plain JavaScript. State is held in memory and is shared by everyone using the page.
- `library.py` maps each control to its clauses, how long its evidence stays fresh and how many days a fix takes. `rules.py` holds the gap, forecast and client update rules. `sample.py` builds the clients with dates relative to today.
- Tests cover the three kinds of gap, framework scoping, the analyst queue, the client update wording and the refused sign off.
- Not included: live connections to cloud accounts or compliance tools (the evidence is sample data), sign in, a database, and the Type 2 observation window. The clause mapping is a working sample, not audit advice.

Run it:

```sh
docker build -t grc-engagement-desk . && docker run --rm -p 8080:8080 grc-engagement-desk
```
