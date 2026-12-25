# Cutover desk for Rails on Kubernetes

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://rails-kube-cutover-desk.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Ruby 3.3](https://img.shields.io/badge/Ruby-3.3-CC342D?logo=ruby&logoColor=white)](https://www.ruby-lang.org/)
[![Rails 8.1](https://img.shields.io/badge/Rails-8.1-D30001?logo=rubyonrails&logoColor=white)](https://rubyonrails.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

An old payments application on a few servers assumes there is only one server. Moving it to
Kubernetes can then send a payment twice or miss a bank deadline. This app points at those
assumptions and answers whether a release can go out at a given minute.

**Live demo: [rails-kube-cutover-desk.demo.tanglement.ai](https://rails-kube-cutover-desk.demo.tanglement.ai)**

All code, schedules, traffic and payments are invented.

![A batch under review with the scanner findings and manifest](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rails-kube-cutover-desk/docs/main.webp)

## Try it

1. Open the ACH origination batch and press **Review with the model**. You see the model's reading, the scanner's findings with line numbers and a manifest.
2. Open **Release window**. At 15:50 the release is blocked. Press **Run the drill** to see a batch rerun with and without an idempotency key.
3. Set **How the batch runs** to **Kubernetes Job (not touched by a rollout)** and press **Check**. The verdict changes to safe.
4. Open **Rollback** and try the three cases. Press **Draft the on-call note with the model**.
5. Return to **Workloads** to see the database connections, which fit when idle and run out during a deploy. Then open **Eval**.

## What it does

| Part | What it shows |
|---|---|
| Workloads | Six sample programs, your own pasted code, and the connection budget |
| Release window | Blocked or safe at a chosen time, an override with a reason, and the rerun drill |
| Rollback | Canary error rates minute by minute and the decision |
| Eval | How often the scanner is right on hand-labelled cases, and where it fails |
| Audit | Reviews, releases that went ahead, on-call note requests and gateway errors |

## How the AI is kept honest

- **The model advises and rules decide.** The manifest, release verdict and rollback decision come from code. The limit: the model's wording is shown beside them and can be wrong.
- **A wrong kind from the model is flagged.** A workload kind that differs from the rules is rejected. The limit: a concern is checked by its line number alone.
- **A note's digits are looked up in the data.** The limit: a number with a comma is checked in pieces, numbers in words pass, and so do real numbers in a false sentence.
- **A blocked release needs a written reason.** It must be at least 10 characters and goes in the audit log, cut if long. The limit: nobody checks who wrote it, and the release is simulated.

![The release window blocked at 15:50 with the drill result](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/rails-kube-cutover-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  S[Ruby source] --> H[Hazard scanner] --> Y[Manifest rules]
  S --> M[LLM gateway, if set] --> C[Review checks]
  H --> C
  B[Batch times] --> G[Release gate]
  E[Canary samples] --> J[Rollback rule] --> N[On-call note]
  G --> L[(SQLite audit)]
```

## Stack

| Layer | Choice |
|---|---|
| Server | Ruby 3.3, Rails 8.1 |
| Page | Rails views with Stimulus |
| Database | SQLite |
| Tests | Minitest and a scanner eval |

## Run it

You need Ruby 3.3. From this folder:

```sh
bundle install
bin/rails db:prepare
bin/rails test
bin/rails eval
bin/rails server
```

Then open http://localhost:3000. Set LLM_GATEWAY_URL to a model gateway that needs no key to use a model.

## Technical details

- **Scanner.** It looks for nine kinds of hazard by pattern, so it misses code that hides a call behind a variable or a method.
- **Manifest.** The rules give the sample ACH batch a CronJob that forbids overlap and sets retries to zero, because the scanner finds an unkeyed payment call. It is a starting point, not a production chart.
- **Rollback rule.** A minute breaches when the canary error rate is above twice the baseline, at least 1%. Three in a row roll back. A minute under 200 requests is not judged.
- **Drill.** 200 invented payments, stopped after 120 and rerun, written to a real table. No bank is called.
- **Data.** In production the database is a file in /tmp.
- **Not included.** A real cluster, deploys or bank connections. The batch times are fixed examples.
