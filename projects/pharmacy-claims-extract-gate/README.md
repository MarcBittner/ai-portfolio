# pharmacy-claims-extract-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://pharmacy-claims-extract-gate-demo.tanglement.dev

![files, plan sponsor dashboard and the breakdown of one figure](docs/screenshot.png)

A pharmacy benefits team sends each plan sponsor a monthly claims extract and a dashboard. One late file, one renamed column or a few bad rows can make both wrong without anyone noticing. This demo takes three claim files from landing to extract, refuses to publish until they add up, and shows where every dollar on the dashboard came from. All plans, claims and files are invented.

## Try it

1. Press **Reset sample data**. Two files have arrived. All three plans read **Held** because the mail-order file is missing.
2. Press **Land mail-order file**. It is rejected: `plan_paid` is missing and `amt_plan_paid` is new. No dashboard figure moves.
3. Press **Map amt_plan_paid to plan_paid and replay**. The file loads from the rows already landed, all three files read **Reconciled**, and two plans read **Ready**.
4. Press the dollar figure on **Northfield Schools plan**. You see counted, reversed and duplicate rows by file, three held rows with their reasons, and notes with personal details masked.
5. Type a reason in the **Reason** box, press **Sign off held rows**, then **Publish extract** on that plan. Press **Download CSV** to get the file. It holds member tokens, not member ids.

## Why it is built this way

- Rows are stored exactly as sent before anything reads them, so a mapping fix replays without asking the sender for the file again.
- A file must match its own trailer: loaded rows plus held rows equal the declared count and dollars, to the cent. Otherwise every extract waits.
- One SQL view decides which claims count. The dashboard, the breakdown and the extract all read it, so they cannot disagree.
- A bad row is never dropped quietly. A person signs off, with a reason, before an extract leaves it out. Each block names the role that owns it.

## Technical details

- Python 3.11, FastAPI, PostgreSQL 15 through psycopg, one plain HTML page.
- `pipeline.py` does land, contract check, transform, reconcile, gate and publish. `schema.sql` holds the tables and the view.
- Personal details in free text are found by pattern (SSN, date of birth, phone, email) and masked before the claims table. Member ids become keyed hashes.
- `/health` for probes, `/metrics` in Prometheus text format, and a run log with row counts and timings on the page.
- `deploy/` has a Kubernetes Deployment and Service and an Argo CD Application. They are reference files with a placeholder image; the live demo does not run on them.
- Tests run against a real PostgreSQL in CI: each gate, the replay, the totals agreeing, and no raw identifier in an extract.
- Not included: sign-in, real transports, a separate warehouse, distributed processing. The landing zone keeps rows as received, and visitors share one dataset that resets on restart.

```sh
docker build -t pharmacy-claims-extract-gate . && docker run -p 8080:8080 pharmacy-claims-extract-gate
```
