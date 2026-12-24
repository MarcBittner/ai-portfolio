# Fusion Interface Recovery Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fusion-interface-recovery-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Node 22](https://img.shields.io/badge/Node-22-5FA04E?logo=nodedotjs&logoColor=white)](https://nodejs.org/)
[![saxon-js](https://img.shields.io/badge/saxon--js-XSLT_3.0-555555)](https://www.npmjs.com/package/saxon-js)

A finance office moves to a new accounting system, but travel claims and grant payments still
arrive as files from older systems. When one record is wrong or the new system is down, someone
has to find it, fix it and show that no money was lost or paid twice. This desk does that work.

**Live demo: [fusion-interface-recovery-desk-demo.tanglement.dev](https://fusion-interface-recovery-desk-demo.tanglement.dev)**

All travelers, grants and amounts are invented, and the accounting system is simulated.

![Two interfaces after a run, with the reconciliation table and the held records](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fusion-interface-recovery-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**. Under **Travel vouchers to Payables invoices**, press **Run**. It reports 6 posted and 4 held, and **Reconciliation** still reads **BALANCED**.
2. Under **Grant disbursements to General Ledger**, press **Run**. The import service answers 503 and no record is posted. Press **Retry**, and 8 records post.
3. In **Fault queue**, find a row that says component OIG has no mapping. Choose `0300-Oversight` and press **Add mapping**. Both OIG records post at once.
4. Press **Correct payee**, then **Move date**. The queue is empty and all 10 vouchers are posted.
5. Press **Run** on the vouchers again. The same file comes in a second time, and all 10 records are skipped as already received.

## What it does

| Part | What it does |
|---|---|
| Interfaces | Runs each of the two files and shows the result in one line |
| Reconciliation | Compares count and amount: in the file, posted and held |
| Fault queue | Shows why each record is held, with the control that fixes it |
| Posted to Fusion | The records that went through, with account and date |
| Interface spec | Field mappings, checks, the XSLT and the source file |
| Activity | The last 20 runs and corrections |

## Why it is built this way

- **One bad record does not stop the file.** Each record is checked alone and held with a reason, while the rest post. The limit: a record shows its first problem only, so a second one appears after the first is fixed.
- **A file sent twice is posted once.** Each record's key is the file id plus its own number, and a known key is skipped. The limit: the same vouchers under a new file id count as new and post again.
- **An outage leaves nothing half done.** The run stops before the first record is loaded, so a retry starts clean. The limit: the outage is simulated on the first grants run, and a failure partway through a file is not modelled.
- **Totals are checked before and after.** A file whose count or amount differs from its own control totals is refused. After a run, received must equal posted plus held. The limit: two wrong amounts that cancel out pass.
- **A correction meets the same checks.** A payee outside the supplier list or a date in a closed period is refused. The limit: the date test looks at the format and the first open day, so an impossible date such as month 13 gets through.

![A second run of the same file: ten records recognised as already received, and the totals still match](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fusion-interface-recovery-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Voucher and grant XML files] --> X[XSLT mapping in saxon-js]
  X --> T{Control totals match?}
  T -->|no| R[File refused]
  T -->|yes| C{Record checks}
  C -->|pass| P[Posted records]
  C -->|fail| Q[Fault queue]
  Q -->|fix and resubmit| C
  P --> B[Reconciliation]
  Q --> B
```

## Stack

| Layer | Choice |
|---|---|
| Server | TypeScript on Node 22, using `node:http` |
| Mapping | XSLT 3.0 files, compiled with `xslt3` and run by saxon-js |
| Page | TypeScript and plain HTML, no front-end framework |
| Tests | `node:test`, 7 tests |

## Run it

Needs Node 22. The build comes before the tests, because both use the compiled files.

```bash
npm ci
npm run build
npm test
npm start   # http://localhost:8080
```

## Technical details

- **Privacy:** there is no sign-in. State is in the server's memory and shared, so another visitor's reset also resets your view.
- **Money:** amounts are added in whole cents, which avoids rounding drift in the totals.
- **Data:** one file of 10 travel vouchers and one of 8 grant payments, in `sample/`. A restart puts them back.
- **Mapping files:** `xslt/vouchers.xsl` and `xslt/grants.xsl` hold the field mapping, apart from the posting code.
- **Tests:** the mappings, held records, the outage and retry, corrections, and wrong control totals.
- **Not included:** a real accounting system, file upload, a schedule, sign-in and stored history.
