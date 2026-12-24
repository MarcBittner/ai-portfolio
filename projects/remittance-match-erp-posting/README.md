# Remittance matching and ERP posting

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://remit-match-posting-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Ruby](https://img.shields.io/badge/Ruby-3.3-CC342D?logo=ruby&logoColor=white)](https://www.ruby-lang.org/)
[![Rails](https://img.shields.io/badge/Rails-8.1-D30001?logo=rubyonrails&logoColor=white)](https://rubyonrails.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Sidekiq](https://img.shields.io/badge/Sidekiq-7.3-B1003E)](https://sidekiq.org/)

A distributor's customers pay by ACH, wire and lockbox check, and the note with the money is
often messy: no invoice number, a late discount, a short pay. This app matches each payment to
open invoices, posts the certain ones once, holds the rest for a person, and copies the receipt
into the accounting system (ERP).

**Live demo: [remit-match-posting-demo.tanglement.dev](https://remit-match-posting-demo.tanglement.dev)**

All customers, jobs and money are invented.

![Payments received, with posted items and items waiting for a person](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/remittance-match-erp-posting/docs/payments.webp)

## Try it

1. Press **Run the morning batch**. Two payments post on their own and show `ERP: synced`. The others say why they wait.
2. On **WIRE-5521**, read **Matched by**. The note names a job, not an invoice. Type a reason and press **Approve and post**.
3. On a posted payment, press **Send the same request again**. The stored reply comes back and nothing new posts.
4. Set **ERP behaviour** to `ERP rejects: period closed` and press **Set**. Approve **ACH-77188** with a reason. It shows `ERP: failed`, and **Books against ERP** names it.
5. Set the behaviour back to `ERP accepts`, press **Set**, then **Retry ERP sync**. The books show **No differences**.

Press **Reset sample data**, **Match** on the first payment, then **Post 5 times at once** to see one posting and four stored replies.

## What it does

| Part | What it does |
|---|---|
| Payments received | Matching, approval with a reason, a draft note to the customer |
| Books against ERP | Ledger cash against ERP receipts, payment by payment |
| Open invoices | What each customer still owes |
| Audit trail | Who matched, posted and synced what |
| JSON API, version 1 | List payments and post one with an `Idempotency-Key` |

## How the AI is kept honest

- **In matching, the model only names invoices.** When the note has no usable number, code first finds the invoice sets that add up to the payment. A model answer is used only if it is one of those sets; otherwise it is rejected.
- **A model match waits for a person.** It is stored as `needs a person`, and the posting code asks for a reason.
- **Draft notes are checked for invented dollar figures.** A figure written with `$` that code did not compute swaps the draft for a fixed template. Wording and numbers written without `$` are not checked.
- **An instruction in a note is flagged.** A short list of phrases is matched by pattern, so other wordings can pass unflagged; matching and posting still follow the amounts.
- **It works without a model.** If the model does not answer, the job name in the note is used, and the page says so.

![A rejected ERP sync and the books showing the difference](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/remittance-match-erp-posting/docs/erp.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser or API client] --> R[Rails app]
  R -->|row locks, one transaction| P[(PostgreSQL)]
  R -->|invoice names, note drafts| M[Model gateway]
  R -->|job| Q[(Redis)]
  Q --> S[Sidekiq worker]
  S -->|external id| E[Stand-in ERP]
  S --> P
```

## Stack

| Layer | Choice |
|---|---|
| App | Ruby 3.3, Rails 8.1, server-rendered pages, Puma |
| Data | PostgreSQL 17 with check constraints, unique indexes and double-entry ledger rows |
| Jobs | Sidekiq 7.3 on Redis, inside the web process |
| Model | Any model behind an OpenAI-style endpoint; the page names the one that answered |
| Tests | Minitest against real PostgreSQL |

## Run it

Needs Docker. Without `LLM_GATEWAY_URL` the app runs on the job-name rule and templates.

```bash
cd projects/remittance-match-erp-posting
docker build -t remit .
docker run --rm -p 8080:8080 remit
```

Then open http://localhost:8080.

## Technical details

**Posting once.** A posting takes a PostgreSQL advisory lock on the key, locks the payment and its invoices with `FOR UPDATE`, writes the ledger rows and stores the reply in one transaction. A repeat returns the stored reply. The same key for a different request is refused with 422.

**ERP sync.** Each receipt carries the external id `pay-<payment id>`, and the stand-in ERP is asked for it before creating one, so a lost reply does not create a second receipt. Timeouts are tried up to four times. A business rejection is not retried. The job is queued after the transaction commits; there is no sweeper for a crash between the two.

**Rules.** A 2% discount counts within 10 days of the invoice date. A payment with the same bank trace and amount as an earlier one is held. Matching by amount looks at sets of up to three invoices.

**Privacy and limits.** Each browser gets its own copy of the data, and the newest 200 copies are kept. Model calls are capped at 30 per copy. Data is lost when the app restarts. The page shows your API token; it opens only your copy.

**Tests.** `bin/rails test` covers matching, concurrent posting, ERP retries and the API.

**Not included.** A real bank or lockbox feed, a real ERP connector, card or ACH origination, user accounts and encryption at rest.
