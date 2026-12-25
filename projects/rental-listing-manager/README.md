# Rental listing manager

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rental-listing-manager-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Kotlin](https://img.shields.io/badge/Kotlin-7F52FF?logo=kotlin&logoColor=white)](https://kotlinlang.org/)
[![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)

A property manager has to put rental units in front of renters and keep them accurate.
This app drafts, publishes and updates listings, loads a spreadsheet of units, and reviews
a sample code change before a person merges it.

**Live demo: [rental-listing-manager-demo.tanglement.ai](https://rental-listing-manager-demo.tanglement.ai)**

All buildings, rents and companies are invented.

![The listings table with one unit open in the form](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rental-listing-manager/docs/main.webp)

## Try it

1. On **Listings**, click the row for unit 201 and press **Publish**. It is refused with "headline: 10 to 80 characters to publish".
2. In **Headline** type "Bright studio near the waterfront", press **Save changes**, then **Publish**. The history lists the edit and the publish.
3. Under **Signed in as** choose "Pinecrest Residential". The table shows that partner's units only.
4. Choose "Harbor Row Management" again, open **Bulk import** and press **Import**. The result reads 1 created, 2 rejected. Press **Import** again and it is marked as a replay.
5. Open **AI change review** and press **Run review** on each draft. The first asks for changes with 5 findings; the revised one is approved.

Visitors share the data. If unit 201 was already published, or the import already run, you
will see that instead, until the service restarts.

## Screens

| Screen | What it does |
|---|---|
| Listings | Table, filters, a form for one unit and its history |
| Bulk import | Takes comma-separated rows and creates drafts from them |
| AI change review | Two sample changes, fixed checks and a model note |
| Design choices | Six short notes on how the service is built |

## How the AI is kept honest

- **The verdict comes from fixed checks.** Plain code looks for partner scope, a version check, built SQL text, reads in a loop and a missing test. Limit: these are text patterns, so a change written another way can get past them.
- **The model only writes a note.** Its text is shown under the findings and labelled with the tier that answered. Limit: the note is not checked, and it may be cut off.
- **Without a model the findings stand alone.** When the call fails or returns nothing, the page says no model answered. Limit: the page waits for that call before it shows the findings.
- **Only the two sample changes can be reviewed.** The request names a case, and the text comes from the server. Limit: you cannot try your own change.

![The first draft with its findings and the model note](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rental-listing-manager/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  UI[React screen] -->|JSON and CSV| API[Kotlin HTTP server]
  API --> Service[Listing service]
  Service --> DB[(H2 in memory)]
  API --> Checks[Review checks]
  API -->|optional| Model[Model gateway]
```

## Stack

| Part | Used |
|---|---|
| Service | Kotlin on the JDK HTTP server, JDBC |
| Database | H2, in memory |
| JSON | Jackson |
| Screen | React 18, TypeScript, bundled with esbuild |
| Build and tests | Gradle, kotlin.test |

## Run it

You need JDK 21, Gradle and Node. From this folder:

```sh
cd web && npm install && npm run build && cd ..
mkdir -p src/main/resources/static
bash -c "cp web/dist/* src/main/resources/static/"
gradle test
gradle run
```

Then open http://localhost:8080. Set `LLM_GATEWAY_URL` to get model notes.

## Technical details

- **Access:** there is no sign-in. `/api/partners` hands out each partner's key, so the separation shows how queries are scoped and does not protect data.
- **Scope:** reads of listings and properties filter by the partner of the key. Reading another partner's listing answers 404.
- **Edits:** a save or a status change sends the version it read. An otherwise valid request with an old version gets 409.
- **States:** draft and paused units can be published, published ones paused, published or paused ones rented, and rented ones reopened.
- **Import:** the result of an accepted file is stored under its `Idempotency-Key` for that partner. A later request with the same key returns it even if the rows changed. Rows are split on commas, with no quoting.
- **Not included:** photos, a renter-facing site, user accounts and a database that survives restarts.
