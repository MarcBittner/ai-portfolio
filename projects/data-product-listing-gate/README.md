# Data Product Listing Gate

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://data-product-listing-gate-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A data catalog such as Collibra records who may see names or medical codes. Databricks Unity Catalog decides who really sees them. When the two drift apart, a data product goes on the marketplace and leaks. For the team that decides what gets listed, this app compares the two, says whether a product may go out, and looks for a fix that takes nothing from approved readers.

**Live demo: [data-product-listing-gate-demo.tanglement.dev](https://data-product-listing-gate-demo.tanglement.dev)**

All tables, groups, people and requests are invented.

![The verdict and who reads what](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/data-product-listing-gate/docs/screenshot.png)

## Try it

1. Open **Unit Readiness**. The verdict is "Do not list Unit Readiness yet": three groups read protected columns without an approval for them. Press a cell under **Who reads what** to see the grant lines behind it.
2. Under **Labels waiting for the data steward**, press **Accept as** PHI. The column was copied from a medical table without its label.
3. Press **Make the plan**. For `full_name`, five of six fixes are rejected. Tagging it cuts off an approved team. Revoking on the table changes nothing, because the right comes from the schema.
4. Press **Simulate a late grant**, then **Run the steps**. The app refuses, because the files changed after the plan was made. Press **Make the plan again**, set **Run up to step** to 2 and run. Four open reads are left. Plan and run once more, and the product is ready to list.
5. Set **Review date** to 1 April 2027. An approval has ended, but its mask still lets the group through. The verdict goes back to "Do not list".

## What it does

| Part | What it does |
|---|---|
| Verdict | Hold, Fix first or Ready for each data product, with the reason |
| Who reads what | Each group against each protected column: approved, not approved, masked or blocked |
| Labels waiting for the data steward | Columns built from protected ones that nobody has labelled, with two buttons to decide |
| The change that closes it | The options with their results, then the SQL in order, with open reads after each step |
| Download decision record | A Markdown file with findings, rejected options and statements |
| The files under review | Five files to edit, paste or load from disk |

## Why it is built this way

- **It works out real access, for columns only.** Grants pass down from catalog and schema, groups nest, and a view reads with its owner's rights. Two different masks on one column make the read fail. Row filters are noted, not judged.
- **It runs each option instead of arguing for it.** A fix is applied to a copy, and access is worked out again. It passes only if it closes the reads, opens nothing elsewhere and cuts no approved reader. If none passes, a person has to decide.
- **It finds access that no single group explains.** In **Personnel Master**, one person reads home addresses by combining two groups that are harmless alone. This needs both groups in `groups.csv`.
- **It plans for a run that stops halfway.** The state is worked out after each statement. A step where approved readers are cut off says "Do not stop here". It warns, it does not block.
- **It stops at SQL it does not know.** The review ends with file and line, because a skipped grant could be the leak. Your export may need lines taken out first.

![The options for one column, each with its result](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/data-product-listing-gate/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[React page, holds the files] -->|five files and a date| A[FastAPI]
  A --> R[SQL and CSV readers]
  R --> E[Access rules: grants, groups, views, masks]
  E --> V[Review: verdict and findings]
  V --> P[Planner: tries each fix on a copy]
  P --> E
  P --> S[Ordered SQL and decision record]
```

## Stack

| Layer | Choice |
|---|---|
| Service | Python 3.11, FastAPI, Pydantic |
| SQL reader | Written for this app, in `src/listinggate/sqlread.py` |
| Page | TypeScript, React 18, Vite |
| Tests | pytest and Vitest |

## Run it

Needs Docker.

```bash
docker build -t data-product-listing-gate .
docker run -p 8080:8080 data-product-listing-gate
```

Then open port 8080 in a browser.

## Technical details

- **Privacy:** the server stores nothing. Each request carries its files, which stay in the browser tab, so a server restart loses nothing.
- **Input:** Unity Catalog SQL, plus four CSV files for groups, column lineage, catalog labels and access requests. The CSV headers are fixed.
- **Limits:** a view may read one table. A mask takes one parameter. A policy below a view is judged for the person asking, as with `use_session_identity = true`. Where the view's owner is left out of that policy, the page says what would change. Cases that are too large are refused.
- **What counts as readable:** hashes and pieces of up to four characters count as masked. A test on the data itself counts as open.
- **Tests:** the sample's findings are compared with a list worked out by hand. Others cover late grants, half-finished runs, ended approvals and hostile input.
- **Not included:** a live connection to Collibra or Databricks, sign-in, and a language model.
