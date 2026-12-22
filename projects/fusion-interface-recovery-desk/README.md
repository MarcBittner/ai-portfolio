# fusion-interface-recovery-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://fusion-interface-recovery-desk-demo.tanglement.dev

![interfaces, reconciliation and fault queue](docs/screenshot.png)

An agency moving its accounting to Oracle Fusion Cloud still has other systems sending it files: travel, grants and more. When a record is wrong or the target is down, someone has to find it, fix it and prove nothing was lost or paid twice. This demo runs two such interfaces, holds bad records with a plain reason, lets you correct and resubmit them, and shows that the totals still match the source file. All data is invented.

## Try it
1. Press **Reset sample data**. Under **Travel vouchers to Payables invoices**, press **Run**. It reports 6 posted and 4 held, and **Reconciliation** says BALANCED.
2. Under **Grant disbursements to General Ledger**, press **Run**. The import service answers 503 and nothing is posted. Press **Retry**: 8 posted.
3. In **Fault queue**, choose `0300-Oversight` in the Fund list on a component OIG row and press **Add mapping**. Both OIG records post. Then press **Correct payee** and **Move date**. The queue is empty.
4. Under **Travel vouchers to Payables invoices**, press **Run** again. All 10 are skipped as already received, so nothing is paid twice.
5. In **Interface spec**, open an interface and press **View XSLT** or **View source file**.

## Why it is built this way
- Mapping is XSLT 3.0, kept in its own files, because that is what an Oracle Integration Cloud mapper produces and a reviewer can read it line by line.
- A bad record is held alone instead of failing the file, so one wrong payee does not stop the other payments.
- Each record has a key made from the file id and record number. Sending a file again cannot post it twice.
- The file's own record count and amount are checked before anything loads, and again in the reconciliation table afterwards.

## Technical details
- TypeScript on Node 22, no web framework. XSLT runs in SaxonJS, compiled at build time.
- `xslt/` holds the mappings, `sample/` the source files, `src/engine.ts` validation, fault queue and reconciliation, `web/` the screen.
- Data is held in memory, shared by all visitors, and reset by the button or a restart.
- Tests (`node:test`) cover the mappings, held records, the outage and retry, duplicate files, corrections and wrong control totals.
- Not included: a real Oracle tenant or Integration Cloud runtime, Visual Builder, sign-in and persistence.

```sh
docker build -t fusion-interface-recovery-desk . && docker run -p 8080:8080 fusion-interface-recovery-desk
```
