# Billing Run Recovery Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://billing-run-recovery-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Ruby 3.3](https://img.shields.io/badge/Ruby-3.3-CC342D?logo=ruby&logoColor=white)](https://www.ruby-lang.org/)

A monthly billing job stops half way. Run it again, and some merchants pay twice. Leave it, and others are never billed.
This desk reads the invoices, the worker log and the card processor's export, and works out the one safe step for each invoice.
It then runs those steps, and survives a crash while doing so.

**Live demo: [billing-run-recovery-desk-demo.tanglement.dev](https://billing-run-recovery-desk-demo.tanglement.dev)**

All merchants, invoices and prices are invented, and the card processor is simulated.

![The answer to a rerun, with four ways out compared](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/billing-run-recovery-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data** and read the first table. A rerun on worker 2.15.0 charges 63 merchants a second time. Rolling back to 2.14.3 first still charges 57. The recovery plan charges none.
2. Press **Wait for proof** and open an invoice. The panel shows its calls, its charges and the reason.
3. Press **Approve plan**. Leave **Kill the worker at step** ticked at 40 and press **Run recovery**. The worker dies after the processor acted and before the result was saved.
4. Press **Resume recovery**. 39 finished steps are skipped and one is sent again under the same key. The processor returns its first result, so no money moves twice.
5. Press **Take a fresh export**. The waiting invoices now have an answer: 3 refunds, 7 ledger corrections and 2 charges. Approve and run that plan, and only the 4 invoices that need a person are left.

To see the advice change, reset and set **Time of the decision (UTC)** one day later, then press **Apply rules**. The processor has forgotten the old keys, so 17 invoices move from asking again to waiting.

## What it does

| Part | What it does |
|---|---|
| Ways out | Runs each option on a copy of the simulated processor and counts the harm |
| The plan, invoice by invoice | One step per invoice, with the evidence and the reason. **Download plan (CSV)** saves it |
| What each worker version sends as its key | Reads from the log whether a retry repeats its key |
| Rules the plan depends on | Key lifetime, export delay, refund limit and time. Shows which invoices move, and why |
| Update for finance and support | The same plan in plain words |
| Recovery journal | Each step before it is sent and after its result is known |
| Use your own files | Paste or upload your own invoices, log and export |

## Why it is built this way

- **A missing charge is not proof.** The export proves that a charge is absent only up to its end, less the time it can be late. Newer calls without an answer are asked again under the same key, or they wait.
- **A key is trusted only while it lives.** A retry must repeat the one key that was used, with the same amount, at least 30 minutes before the processor forgets it.
- **The recovery can crash too.** Every step is written to the journal before it is sent. A test kills the worker at each step in turn and expects exactly the same money at the end.
- **Some money is not moved by software.** Disputed charges, wrong currencies and invoices marked paid without a payment go to a person. So do refunds above the limit, until someone presses **Release refund**.
- **An approval belongs to one plan.** If a rule, a release or a new export changes the plan, its approval no longer counts.

![An invoice that has to wait for proof](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/billing-run-recovery-desk/docs/detail.png)

## Architecture

```mermaid
flowchart LR
  B[Browser: keeps the list of steps] -->|all steps, each time| G[Go service: decides, runs, compares]
  G -->|contract v1| R[Ruby service: works out what is due]
  G --> P[Simulated card processor]
  G --> J[Recovery journal]
```

## Stack

| Layer | Choice |
|---|---|
| Recovery | Go, standard library only |
| Invoice amounts | Ruby 3.3 with WEBrick |
| Between them | JSON over HTTP, one contract file tested from both sides |
| Page | HTML, CSS and JavaScript without a build step |
| Tests | Go `testing` with the race detector, Minitest |

## Run it

Needs Go 1.24 or newer and Ruby 3.3 with Bundler.

```bash
bundle install
go run .              # http://localhost:8080, starts the Ruby service too
go test -race ./...
bundle exec rake test
```

## Technical details

- **Privacy:** the server stores nothing. The browser tab keeps the reader's steps and files and sends them with each request. The Go service keeps the last 8 price answers in memory, with invoice ids and amounts. A restart loses nothing.
- **If the Ruby service is down:** the plan can still be read, but not approved, because its amounts are not checked. The Go service starts the Ruby service again.
- **Assumption:** a worker writes its log line before it calls the processor.
- **Your own files:** unanswered calls newer than the export are taken as gone through (the worst case). Limits: 5,000 invoices, 6 MB.
- **Money:** whole numbers in the smallest unit. Amounts in different currencies are never added together.
- **Data:** `script/sample.rb` builds 412 invoices from a fixed seed.
- **Not included:** sign-in, a real card processor, a database, a journal on disk.
