# Device Identity Rule Rollout

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://device-identity-rule-rollout-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

When a repair shop swaps a phone's mainboard, the phone gets a new IMEI. Systems that say "same IMEI, same phone" then
split one phone into two records, or mix two phones into one. This page helps the engineering manager who has to fix that
rule decide which partners can switch, when, and what to correct.

**Live demo: [device-identity-rule-rollout-demo.tanglement.dev](https://device-identity-rule-rollout-demo.tanglement.dev)**

All partners, phones and credits are invented.

![Advice for each group of partners, with the reason and the next step](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/device-identity-rule-rollout/docs/screenshot.png)

## Try it

1. Read the answer at the top. The blue line names the next step. Only Cobalt Mobile can switch. Fern Refurb and Harbor Takeback share changed phones, and one of them has not agreed to withdraw certificates.
2. In that line, press **Mark as agreed**. The advice turns around: that pair switches, and Cobalt Mobile waits, because the 6 hours for corrections go where waiting loses the most money. Set **Hours for corrections** to `8` and both can switch.
3. Under **What changes for each phone**, open a **Credit refused by mistake**. A board from a dismantled phone went into another one. The live rule took them for the same phone and refused the second owner's credit.
4. Press **Try repairs only**. It gets **Do not switch**: it splits phones that are whole today. **Try all three** goes back.
5. Press **Download backfill SQL**. **Reset sample data** starts over.

## What it does

| Part | What it does |
|---|---|
| Who can switch | Advice for each group of partners: certificates to withdraw, wrong credits, hours of work, and the next step |
| What changes for each phone | Event by event, the record under the live rule, the record under the new rule, and the reason |
| If you release less of the rule | Counts what still contradicts the log for each smaller release |
| Backfill for the partners that switch | A PostgreSQL script, and one that undoes it |
| Partner terms | Notice in working days, the day they were told, and whether they must agree |
| Use your own log | Paste or open a CSV of up to 3,000 events |

## Why it is built this way

- **A sticker and a board are two different names.** After a swap, the sticker still shows the old IMEI while the software shows the new one. The new rule treats a label read as the housing and an electronic read as the board. It assumes the first IMEI it sees on a phone is also the one on its sticker.
- **Partners that share a changed phone switch together.** Two partners reading one phone under different rules would get different records. The grouping comes from the log, so a phone that is not in the log cannot tie partners.
- **A rule that causes new splits is stopped.** Before advice is given, the app looks for second records that the live rule does not open. Finding one blocks that group. It finds only splits that this log shows.
- **Unclear reads wait for a person.** A misread IMEI, or a board that turns up without a repair, is held and gets no record. Holding costs time: 10 minutes for each event in the work estimate.
- **The backfill checks before it writes.** It locks the table and compares the reviewed events. If one differs, or a newer event sits on the same records, it stops and changes nothing. It does not see a newer event that opened a record of its own.

![A board from a dismantled phone, read under the live rule and the new rule](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/device-identity-rule-rollout/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: log, terms, rule] -->|POST /api/review| P[parse.py: check each line]
  P --> R[records.py: replay under both rules]
  R --> V[review.py: certificates, credits, notice, hours]
  V --> B
  V -->|POST /api/backfill| S[backfill.py: PostgreSQL script]
  S --> B
```

## Stack

| Layer | Choice |
|---|---|
| Back end | Python, FastAPI, Pydantic |
| Front end | HTML, CSS and JavaScript modules, no build step |
| Output | SQL for PostgreSQL |
| Tests | pytest, with the backfill run in a real PostgreSQL |

## Run it

Needs Python 3.11 or newer. Then open port 8080.

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest -q
.venv/bin/uvicorn identityrollout.main:app --port 8080
```

## Technical details

- **Privacy:** the server works on the log in memory and stores nothing. Your browser keeps the log and settings until you press **Reset sample data**.
- **Certificates:** one counts as proven when the same phone passed a test in the 30 days before it, with no board swap in between.
- **Work estimate:** 30 minutes for a certificate, 45 for a credit, 10 for a held event. Assumptions, set in `src/identityrollout/review.py`.
- **Money:** weekly loss is the wrong credits in the log divided by its weeks, at least one.
- **Data:** 300 events from six partners over 53 days. IMEIs start with 001, a range for test devices.
- **Tests:** small logs worked out by hand. The SQL test needs `DATABASE_URL` and `psql`, and is skipped without them. It runs the script, repeats it, undoes it, then adds a late event.
- **Not included:** sign-in, public holidays, a live partner feed.
