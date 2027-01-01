# At which law firm will the release break?

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://release-scale-invoice-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
![Apex](https://img.shields.io/badge/Apex-00A1E0?logo=salesforce&logoColor=white)
![Node.js 22](https://img.shields.io/badge/Node.js-22-5FA04E?logo=nodedotjs&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)

Billing code that is right at a small law firm can stop at a big one, and a hurried repair can send wrong invoices. Before a release, this app runs a change at 12 firms: does it finish, and is every invoice right to the cent?

**Live demo: [release-scale-invoice-check.demo.tanglement.ai](https://release-scale-invoice-check.demo.tanglement.ai)**

The product, firms, clients, hours and all figures are made up.

![The 12 firms after a run, with the verdict on top](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/release-scale-invoice-check/docs/screenshot.png)

A matter is one client's case. A time entry is one piece of work a lawyer bills for.

## Try it

1. Press **Run it at all 12 firms**. **Do not ship**: Firm K and Firm L are stopped.
2. Press **Firm L**. Line 4 was running when record 50,001 stopped it.
3. Choose **Portions of 2,000 time entries**. Every run finishes, yet 160 matters at 9 firms get wrong invoices. Press **Firm L** to see one matter billed in three pieces next to the right single invoice.
4. Choose **Portions of 50 matters**. It says **Ship**, with a largest portion of 10,139 of 50,000 records.

**Add an index** is the other repair: the query changes, the records read do not, so two firms stay stopped. **Reset sample data** brings back the first visit.

## What it does

| Part | What it does |
|---|---|
| The change | An Apex button that drafts invoices from all time not yet billed |
| Its own tests | 14 checks on 200 time entries, run in our interpreter and not written as an Apex test class. All four versions pass them |
| The 12 firms | Finished or stopped, entries read, invoices right or wrong |
| The proof | The line that was running, or two invoices side by side |
| The count | How often the check is wrong |

## Why it is built this way

- **The Apex really runs.** `@apexdevtools/apex-parser` parses the class. Our interpreter runs it against SQLite and counts records, queries and saves for each transaction. Each batch portion gets fresh limits.
- **Finished is not enough.** A separate module, `plain.ts`, sums each matter with its own query and whole-number money. It shares no code with the class or the interpreter.
- **The maker does not hold the firms' data.** Each firm here is a stand-in made from five counts: matters, entries to bill, the largest matter, the middle matter and matters with a discount.
- **The check is measured.** We made 60 changes of six kinds. The truth is a run on the full made-up firms. The changes' own tests let 29 of 29 faulty ones through. This check let 1 of 29 through and held up 0 of 31 good ones.
- **It says when it cannot tell.** Anything the interpreter does not run gives **Cannot be checked**, never a pass.

The miss: portions of 800 matters. At the full Firm L, five very large matters sit side by side, which the counts do not say. It is a small test with our own cases.

![Three invoices for one matter next to the single right one](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/release-scale-invoice-check/docs/detail.png)

## Who runs it this way

The limits follow these public pages, read on 1 January 2027:

- [Batch Apex](https://trailhead.salesforce.com/content/learn/modules/asynchronous_apex/async_apex_batch): fresh limits for every portion, no promised order.
- [Bulk triggers](https://trailhead.salesforce.com/content/learn/modules/apex_triggers/apex_triggers_bulk) and [large data](https://trailhead.salesforce.com/content/learn/modules/large-data-volumes/conduct-data-queries-and-searches): 100 queries, 150 save statements and 50,000 records in one run.
- [Efficient queries](https://trailhead.salesforce.com/content/learn/modules/database_basics_dotnet/writing_efficient_queries): which fields have an index.
- [DORA metrics](https://dora.dev/guides/dora-metrics/): change fail rate, which this check aims to lower.

## On a real org

The next step is to run these classes with Apex tests in a scratch org filled from the same counts. That was not done.

In a pipeline the check is one command. It exits 0 for ship, 1 for do not ship and 2 for cannot be checked:

```yaml
- working-directory: projects/release-scale-invoice-check
  run: |
    npm ci && npm run build && npm run data
    npm run check -- force-app/main/default/classes/BillWholeMonthByMatter.cls
```

## Architecture

```mermaid
flowchart LR
  P[Web page] --> S[Node server]
  S --> C[check.ts]
  A[Apex class] --> X[Parser] --> I[Interpreter] --> C
  D[(12 SQLite firms)] --> I
  D --> Q[plain.ts] --> C
  C --> V[Ship or do not ship]
```

## Stack

| Layer | Choice |
|---|---|
| Code under test | Apex classes in a Salesforce DX layout |
| Interpreter and server | TypeScript, Node 22, `node:http` |
| Parser | `@apexdevtools/apex-parser` |
| Data | SQLite through `node:sqlite`, one file per firm, built into the image |
| Page | Plain HTML, CSS and JavaScript |
| Tests | Vitest, TypeScript type check |
| Container | Docker on `python:3.11-slim` with the Node binary |

## Run it

Needs Node 22.13 or newer.

```bash
cd projects/release-scale-invoice-check
npm ci
npm run build
npm test
npm run data
npm start
```

Then open http://localhost:8080.

## Technical details

- **Limit:** this is not Salesforce. Time, memory and processor limits are not judged, sharing rules are not run, and the platform's choice of index is not modelled.
- **Limit:** 10,000 saved records per transaction is also enforced. No official page for that one was opened.
- **Limit:** the check stops a batch at the first failing portion. On the platform other portions would still be saved.
- **Privacy:** the page runs four built-in classes, never typed code.
- **Data:** seed 20270101. The five counts and the count result are in `data/`. `npm run count` makes them again.
- **Tests:** limits, split matters, recovery, unknown code, the miss, server and command.
- **Assumption:** the discount is a percent above 10,000 dollars per matter, rounded half up.
- **Left out:** marking time as billed, packaging and installing, an editor for your own class, sign-in.
- **Main choice:** our own interpreter, so the demo needs no org. Not taken: a scratch org, which is truer but needs an account and minutes per run.
- **At ten times the size:** run firms in parallel jobs and keep verdicts per commit. A 20,000,000 entry firm needs the count repeated.
- **People's data:** none is held. With real firms only the counts would leave a firm; the firm's contract and confidentiality duties would govern them.
