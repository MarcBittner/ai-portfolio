# Billing Run Recovery Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://billing-run-recovery-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Go](https://img.shields.io/badge/Go-00ADD8?logo=go&logoColor=white)](https://go.dev/)
[![Ruby 3.3](https://img.shields.io/badge/Ruby-3.3-CC342D?logo=ruby&logoColor=white)](https://www.ruby-lang.org/)

A monthly billing job stops half way. Run it again, and some merchants pay twice. Leave it, and others are never billed.
This desk compares invoices, worker log and card processor export, and picks one step for each invoice.
It then runs those steps, and can be killed and resumed.

**Live demo: [billing-run-recovery-desk-demo.tanglement.dev](https://billing-run-recovery-desk-demo.tanglement.dev)**

All merchants, invoices and prices are invented, and the card processor is simulated.

![The answer to a rerun, with four ways out compared](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/billing-run-recovery-desk/docs/screenshot.png)

## Try it

1. Press **Reset sample data** and read the first table. A rerun on worker 2.15.0 charges 63 merchants a second time. A rerun on 2.14.3 still charges 57. The recovery plan charges none twice.
2. Press **Wait for proof** and open an invoice. The panel shows its calls, charges and reason.
3. Press **Approve plan**. Leave **Kill the worker at step** ticked at 40 and press **Run recovery**. The worker dies after the processor acted and before the result was saved.
4. Press **Resume recovery**. 39 finished steps are skipped and one is sent again under the same key, so no money moves twice.
5. Press **Take a fresh export**. The answer: 3 refunds, 7 ledger corrections and 2 charges. Approve and run that plan. Only the 4 invoices that need a person are left.

To see the advice change: reset, set **Time of the decision (UTC)** one day later and press **Apply rules**. The processor has forgotten the old keys, so 17 invoices move from asking again to waiting, and 3 to one new charge.

## What it does

| Part | What it does |
|---|---|
| Ways out | Runs each option on a copy of the simulated processor and counts the harm |
| The plan, invoice by invoice | One step per invoice, with its evidence. **Download plan (CSV)** saves it |
| What each worker version sends as its key | Whether a retry repeats its key. Without proof in the log, it assumes a new one |
| Rules the plan depends on | Key lifetime, export delay, refund limit and time. Shows which invoices move |
| Update for finance and support | The same plan in plain words |
| Recovery journal | Each step before it is sent and after its result is known |
| Use your own files | Paste or upload invoices, log and export |

## Why it is built this way

- **A missing charge is not yet proof.** The export proves that a charge is absent only up to its end, less the time it can be late. That delay is a setting. Newer calls without an answer are asked again under the same key, or they wait.
- **A key is trusted only while it lives.** A retry must repeat the one key that was used, with the same amount, at least 30 minutes before the processor forgets it.
- **The recovery can crash too.** A step is marked done only after the ledger is written. Tests kill it at each step and expect the same money at the end. The limit: resume before the processor forgets the keys.
- **Some money is not moved by software.** Disputed charges, wrong currencies and invoices marked paid without a payment go to a person. Refunds above the limit wait for **Release refund**. Without sign-in, anyone can press it.
- **An approval belongs to one plan.** If a rule, a release or a new export changes the plan, the approval does not fit it. Set the rule back, and it fits again.

![A recovery that was killed and resumed, and an invoice that has to wait for proof](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/billing-run-recovery-desk/docs/detail.png)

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
bundle exec go run .  # http://localhost:8080, starts the Ruby service too
go test -race ./...
bundle exec rake test
```

## Technical details

- **Privacy:** the server writes nothing to disk. The browser tab keeps your steps and files and sends them each time. The Go service keeps the last 8 price answers in memory.
- **Restart:** the page goes on where it was. Files too large for the tab's storage are gone after a reload.
- **If the Ruby service is down:** the plan can be read, but not approved.
- **Assumption:** a worker writes its log line before it calls the processor.
- **Your own files:** pending charges, and unanswered calls newer than the export, are taken as gone through. Limits: 5,000 invoices, 6 MB.
- **Data:** `script/sample.rb` builds 412 invoices from a fixed seed.
- **Not included:** sign-in, a real card processor, a database, a journal on disk.
