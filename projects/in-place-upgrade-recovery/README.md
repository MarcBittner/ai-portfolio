# in-place-upgrade-recovery

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://in-place-upgrade-recovery-demo.tanglement.dev

![main screen](docs/screenshot.png)

Some health software runs inside the customer's own database. A new release may have to re-score every patient while people keep working, and it can break half-way. This demo picks up such an upgrade after a crash. It continues where it stopped, and it refuses to switch users over while any patient's new score is out of date. The customers, patients and records are invented.

## Try it

1. Press **Reset sample data**. Under **Hospital group North** the upgrade to 2.8.0 has stopped after batch 36 of 61. Users still read 2.7.4.
2. Press **Resume from checkpoint**. Building goes on at batch 37 and takes about 15 seconds. To see a crash, press **Kill worker** on the way: **Scores past the checkpoint** stays 0. Then resume again.
3. Press **Cut over to 2.8.0**. It is refused: 220 patients have an out-of-date score, because a nightly load landed after their batch was built. The table shows the score held and the score they should have.
4. Press **Rebuild 220 patients**, then **Cut over to 2.8.0** again. Now 2.8.0 is live, and the customer's own worklist grows from 421 to 590 rows. **Roll back to 2.7.4** undoes it.
5. Open **Clinic network East** and press **Start upgrade**. Preflight refuses, because two things need the customer. Press **Run as customer administrator** under each failed check, then **Start upgrade**.

## Why it is built this way

- The checkpoint is saved in the same transaction as the scores. A batch is either complete or absent, so there is no half-finished work to clean up.
- The cut-over compares each score with a fingerprint of the records it was made from. A row count would miss a corrected value. The changed patients are spread over every finished batch, so rebuilding by patient saves nearly all of the work.
- The product can only read the customer's records and never locks those tables. Cut-over, roll-back and the refresh after a load take turns on one row of the product's own table instead.
- A running worker is recognised by a database lock, not by a status field. When the worker dies the database drops the lock, so a crash cannot leave the upgrade marked as running.

## Technical details

- Python 3.11, FastAPI (`/docs`), PostgreSQL 15 through psycopg, a plain HTML and JavaScript page.
- Each environment has schemas for the customer's data, the customer's reports and the product. The product works under its own database role with limited rights. The worker is a separate process, and **Kill worker** sends it SIGKILL.
- One Docker image. It starts its own PostgreSQL, or uses `DATABASE_URL` when set. That user must be allowed to create roles, and the demo replaces its own schemas at each start. Visitors share the data.
- Tests: pytest against a real PostgreSQL. They cover a batch that dies half-way, a killed worker, a resumed run that must equal an unbroken one, corrected, deleted, late and new records, a load that commits during the cut-over, roll-back, and preflight.
- Not included: a real model (the score is a fixed formula), sign-in, several workers per environment, and removal of the old table. Batches pause for 0.6 seconds so that you can watch them.

```sh
docker build -t in-place-upgrade-recovery . && docker run -p 8080:8080 in-place-upgrade-recovery
```
