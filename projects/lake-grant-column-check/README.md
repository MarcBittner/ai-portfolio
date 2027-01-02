# Which columns does a data lake change share?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lake-grant-column-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

An outside data platform asks for a table that holds people's phone numbers. This app tells the reviewing
engineer, before the merge, what every reader could then read.

**Live demo: [lake-grant-column-check.demo.tanglement.ai](https://lake-grant-column-check.demo.tanglement.ai)**

The company, tables, people, phone numbers and tags are made up.

![The verdict and the first rows the platform would see](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lake-grant-column-check/docs/screenshot.png)

## Try it

1. Leave **How should the platform get the table?** on **(b) Grant all tagged maintenance** and press **Show what the platform could read**. It says do not merge: 3 personal columns, and 4 tables nobody asked for.
2. Choose **(c) Grant tagged maintenance AND internal**. The platform cannot read the table it asked for, because it cannot hide single columns. It still gets 4 other tables.
3. Choose **(d) Share a copy without 3 columns**. It is ready to merge.
4. Open **Full report: every reader, every table, every column** to see what opens each column.

## What it does

| Part | What it does |
|---|---|
| Menu | Four ways to write the same pull request |
| Result | One sentence, three rows by a real SQL query, three figures |
| Change | The Terraform text, deciding line marked |
| Full report | Each reader, table and column, before and after, and what opens it |
| Reset sample data | Back to the first visit |

From the command line the same check ends with 1 when the change must not be merged.

## Why it is built this way

- **Nobody writes down who sees which column.** One function derives it from tags on databases, tables and columns, grants by tag and by name, old grants, settings and role policies.
- **Unknown is never counted as fine.** A new column missing from the owners' list, or a value Terraform only learns while applying, makes the change wait.
- **Closing a door is not enough.** An old grant by name, or a role that may read the files in S3, opens a column whatever the tags say. The report names it.
- **The answer is tested on changes with known results.** On a second set of 96 changes, run once, it found 64 of 64 planted faults with the right column and reason, and stopped 0 of 32 clean ones. We wrote the cases and the rules, so this shows agreement with our reading, not with a real account.

![The full report with each reader's columns](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lake-grant-column-check/docs/detail.png)

## Who runs it this way

AWS recommends tags for many tables. Its worked example is a test here.

- [Tag-based access control](https://docs.aws.amazon.com/lake-formation/latest/dg/tag-based-access-control.html) and [its considerations](https://docs.aws.amazon.com/lake-formation/latest/dg/lf-tag-considerations.html): inheritance, the example, both methods adding up, lower case.
- [Application integration](https://docs.aws.amazon.com/lake-formation/latest/dg/using-cred-vending.html) and [how it works](https://docs.aws.amazon.com/lake-formation/latest/dg/how-vending-works.html): with full table access switched on, an outside engine gets credentials if it has the whole table; the engine, not AWS, filters columns.
- [Underlying data access](https://docs.aws.amazon.com/lake-formation/latest/dg/access-control-underlying-data.html): a role with its own S3 rights is not stopped by Lake Formation.
- [Plan JSON format](https://developer.hashicorp.com/terraform/internals/json-format) and the provider's [permissions resource](https://github.com/hashicorp/terraform-provider-aws/blob/main/website/docs/r/lakeformation_permissions.html.markdown).
- Palantir on [S3 access](https://www.palantir.com/docs/foundry/available-connectors/amazon-s3/) and [virtual tables](https://www.palantir.com/docs/foundry/data-integration/virtual-tables/): S3 read rights are needed, and the platform's own permissions govern the table there.

These pages were opened on 1 January 2027; the provider page as source text.

After this the platform's own rules decide who sees the table there; this check ends at the door.

## Architecture

```mermaid
flowchart LR
  G[tools/make_lake.py] --> F[Terraform files, grants, owners' list]
  F --> T[terraform plan] --> J[plan JSON]
  J --> A
  B[Browser] --> S[server.py]
  S --> R[review.py: findings and verdict]
  R --> A[access.py: one pure function]
  F --> A
  S --> Q[preview.py: SQLite rows]
```

## Stack

| Layer | Choice |
|---|---|
| Page | HTML, CSS and JavaScript, no packages |
| Server and checker | Python 3.11, standard library only |
| Rows | SQLite in memory; the second table is a real `CREATE TABLE AS SELECT` |
| Input | Terraform for AWS and plan JSON |
| Tests | pytest, ruff |
| Container | Docker, `python:3.11-slim` |

## Run it

Needs Python 3.11 or newer.

```bash
cd projects/lake-grant-column-check
PYTHONPATH=src python3 -m lakecheck check src/lakecheck/data/plans/c-tag-internal.json
python3 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
ruff check src tests && pytest -q
python -m lakecheck
```

Then open http://localhost:8080. With your own files: `python -m lakecheck check plan.json --grants grants.json --owners owners.json`.

## Technical details

- **Terraform:** plans made by Terraform 1.17.3 with the AWS provider 6.75.0, offline, with made-up keys; nothing was applied and no account was asked. A script wrote the state for today's setup. `tools/terraform_plans.sh` makes them again.
- **Unknown values:** what AWS fills in by itself, in fields the files do not set, is ignored.
- **Data:** 6 databases, 24 tables, 207 columns, 8 readers, invented.
- **Privacy:** no sign-in, no upload, no visitor data stored.
- **Assumption:** the platform fetches whole tables, and the data owners' list is right.
- **Only inline role policies are read.** Managed policies, bucket policies and key policies are not.
- **Not tried:** what a real account answers, cross-account shares, row filters, hybrid access mode. A data filter grant is reported as not known.
- **Left out:** an apply button, approvals and a language model. 
- **Main choice:** compute access from the files. The option not taken was asking a real account, which answers only after a grant exists.
- **At ten times the size:** the loop over reader, table, column and grant needs an index, and the report needs paging.
- **Real use:** the checker reads catalog metadata, grants and the owners' list, never rows. Which legal duties apply to the people in those rows was not assessed.
