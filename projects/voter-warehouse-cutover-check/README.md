# Voter warehouse cutover check

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://voter-warehouse-cutover-check-demo.tanglement.dev

![cutover check screen](docs/screenshot.png)

A field organization is moving the records of every door knock, call and text into a new BigQuery warehouse. Before partners and dashboards switch over, someone has to know that no contact was lost, that partners cannot read voters' phone numbers, and that the daily dashboard will not run up the bill. This page checks all three, shows what is wrong, and lets you fix it. All data is invented.

## Try it

1. Open the page. The banner reads **Not ready: 3 of 3 checks block the cutover** and **Cut over** is disabled.
2. Press **Trace row**. The Attempt ID is already filled with a lost contact, and **New table** reads **MISSING: dropped by the loader**.
3. Press **Dedupe on attempt ID**. The first card turns to **PASS** with 0 rows missing, and the traced row is now present.
4. Press **Mask phone and email**, then **Partition by day**. Phone and email read **hidden**, and the query drops under its 250 MB limit.
5. Press **Cut over** to get a cutover record with the row count and a fingerprint of the evidence. Press **Start over** to reset.

## Why it is built this way

- Row totals alone are not enough, so the old and new tables are compared field by field. The first loader treated a second call to the same voter on the same day as a duplicate.
- The access check reads the data as the partner role would see it. A written policy does not prove that the view follows it.
- One file, `policy.json`, names the private columns, the roles and the partition column. The app and the Terraform both read it, so they cannot drift apart.
- Cut over is refused by the server while any check fails. The disabled button is only a convenience.

## Technical details

- Python 3.12 and FastAPI, with a plain HTML and JavaScript page. API docs are at `/docs`.
- SQLite stands in for both warehouses, so the checks are real SQL. Nothing connects to Google Cloud.
- Query size is an estimate: rows in the partitions read, times 34 bytes, with the sample scaled up 1,000 times.
- `infra/main.tf` defines the BigQuery datasets, partitioned tables, policy tags and access for dev, staging and prod. `definitions/` holds the Dataform version of the corrected load. Neither has been applied or run against a cloud project.
- Tests: pytest covers each check, each fix, the refused cutover, row tracing and the shared policy.
- Not included: sign-in, real data, a stored history of cutovers.

```sh
docker build -t voter-warehouse-cutover-check . && docker run -p 8080:8080 voter-warehouse-cutover-check
```
