# Lending Platform Change Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://lending-platform-change-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Java 21](https://img.shields.io/badge/Java-21-007396?logo=openjdk&logoColor=white)
![Spring Boot](https://img.shields.io/badge/Spring_Boot-6DB33F?logo=springboot&logoColor=white)
![Pulumi](https://img.shields.io/badge/Pulumi-8A3391?logo=pulumi&logoColor=white)

Whoever runs a small-loan platform has to keep repayments working, change the cloud setup
without losing data, and keep each lender's records private. This app shows one case of each:
a month-end failure, a risky change that gets stopped, and a fix for one lender reading
another's loan.

**Live demo: [lending-platform-change-desk-demo.tanglement.dev](https://lending-platform-change-desk-demo.tanglement.dev)**

All lenders, borrowers and figures are invented.

![A replayed spike with 880 repayments failing each second](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lending-platform-change-desk/docs/main.webp)

## Try it

1. Press **Replay the spike**. You see "Repayments are failing or waiting": 200 database connections wanted, 90 free, 880 repayments failing per second.
2. Press **Apply the fix**. **Pool size per instance** becomes 4 and the result turns to "Repayments go through".
3. Press **Review change**. The loaded change reads "BLOCKED: do not apply", with a database replacement, an open firewall rule and too many connections among the findings.
4. Press **Load the corrected change**, then **Review change**. It reads "SAFE TO APPLY".
5. Keep **Signed in as** on Amara and **Loan number** on LN-2001, and press **Open loan**. Before the fix the answer is 200 with another lender's borrower. After the fix it is 404.

## What it does

One page with three parts.

| Part | What it does |
|---|---|
| 1. Incident: repayments fail at month end | Works out connections wanted and free from four numbers you can change, then names the cause |
| 2. Infrastructure change: review before apply | Reads a preview of a cloud change and lists what to block or warn about |
| 3. Security fix: one lender can read another's loan | Sends one request to the old and the fixed endpoint and shows both answers |

The review blocks a Cloud SQL database instance or storage bucket that would be replaced or deleted.
On steps that create, update or replace a resource, it also blocks:

- a database instance with deletion protection off
- a firewall rule whose source ranges list `0.0.0.0/0`
- a member starting with "all" in a bucket IAM member or a Cloud Run v2 service IAM member

On those same steps it warns about a bucket without public access prevention.

## Why it is built this way

- **The replay and the review share the connection sum.** Both keep 10 connections back and divide the rest among instances. The limit: it is a model that assumes 80 requests per instance and 25 ms per query, not a load test.
- **The review reads the JSON from a Pulumi preview.** The same code runs as a command that exits 1 when a change is blocked. The limit: it applies only the rules listed above, and a preview with an empty step list reads as safe.
- **Unchanged resources count toward connections.** The database limit and pool size are read from steps marked unchanged too. The limit: the check is skipped when the preview sets no `max_connections` flag.
- **The loan fix is in the data lookup.** The fixed endpoint returns a loan only when its lender is the officer's, and answers 404 for another lender's loan. The limit: there is no sign-in, the officer is named in a request header.

![A blocked change with its findings and fixes](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/lending-platform-change-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser page] --> C[Spring Boot controller]
  C --> M[Connection model]
  C --> R[Preview review]
  R --> M
  C --> L[(Loan book in memory)]
  J[preview.json] -->|review command| R
```

## Stack

| Layer | Choice |
|---|---|
| Service | Java 21, Spring Boot |
| Screen | One static HTML page with its own script |
| Data | No database: the loan book stays in memory |
| Infrastructure code | Pulumi in TypeScript, for Cloud Run, Cloud SQL, Cloud Storage and a container cluster |
| Tests | JUnit |

## Run it

Needs JDK 21 and Gradle 8.10. Run these from `projects/lending-platform-change-desk`, then open http://localhost:8080.

```bash
gradle test bootJar
java -jar build/libs/app.jar
```

To review a preview file from the command line:

```bash
java -jar build/libs/app.jar review src/main/resources/static/preview-risky.json
```

## Technical details

- **Infrastructure:** `infra/` holds the Pulumi program. It stops with an error when instances times pool size is more than the database can give. `ci.sh` typechecks it.
- **Pipeline:** `bitbucket-pipelines.yml` tests, previews the change and runs the review on it. It was not run here.
- **Data:** two loan officers at two lenders, and two loans.
- **Old endpoint:** `/api/before/loans/{id}` is left in on purpose to show the fault. It returns invented data only.
- **Tests:** the connection sum, the blocked and safe changes, the access fix and bad input.
- **Not included:** sign-in and a real database.
