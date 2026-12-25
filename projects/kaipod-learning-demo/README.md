# Microschool back office: applications, waitlist, attendance and billing

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Ruby](https://img.shields.io/badge/Ruby-CC342D?logo=ruby&logoColor=white)](https://www.ruby-lang.org/)
[![Rails](https://img.shields.io/badge/Rails-D30001?logo=rubyonrails&logoColor=white)](https://rubyonrails.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Redis](https://img.shields.io/badge/Redis-DC382D?logo=redis&logoColor=white)](https://redis.io/)

The founder of a small school has to review applications, keep a waitlist, mark attendance and charge
tuition, often alone. This app does those jobs on one site and keeps a record of who decided what.

The school, the families and the children are invented.

![The application review page with the first flagged application open](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/kaipod-learning-demo/docs/main.webp)

## Try it

1. Start it as in Run it and open the page. A flagged application is already open, with rules R1 (class full) and R3 (records missing) open and its approve button disabled.
2. Open **Classes and waitlist**, then the Explorers class (6 of 6 seats). Press **Enroll** with the filled-in student: the family goes on the waitlist at position 1.
3. Press **Withdraw** on any student. The waiting family gets the seat and a draft notice appears. Press **Mark as sent**; nothing is really sent.
4. Open **Family billing** and press **Run monthly invoices**. After the job ends it says how many charges were created. Press it again right away: it creates none.
5. Open **Audit trail** to see your moves and the line saying the chain is intact.

## Screens

| Screen | What it does |
|---|---|
| Applications | Lists applications and shows broken rules for those in review |
| Classes and waitlist | Seats, waiting families, withdrawals and family notices |
| Attendance | Mark present, late or absent and get a weekly note |
| Family billing | Run monthly invoices and post payments |
| Audit trail | Lists decisions, promotions, payments and invoice runs |

The four rules are: class full, outside the age band, records missing and unpaid balance. The age
and balance rules can be waived with a written reason of 12 characters or more.

## Why it is built this way

- **Code decides approvals and promotions.** A model, if one is set up, only words the family notice and the attendance note. Limit: its wording is checked only in part, see below.
- **Approving from the review page is refused on the server while a rule is open.** The disabled button is not the only guard. Limit: the **Enroll** form on a class page checks names, age and seats, not unpaid balances.
- **One withdrawal fills one seat.** It runs inside a lock on the class, and withdrawing the same student again does nothing. Limit: a waiting family with an open rule is skipped.
- **Each audit row is chained to the one before it.** It stores a SHA-256 of its text and of the earlier row, and the page says intact or BROKEN. Limit: times are not covered, removing the newest rows goes unnoticed, and text with a `|` in it can be moved between fields unnoticed.
- **A repeated payment key credits nothing twice.** The same key with another amount is turned down. Limit: a new key is a new payment.

![The class page after a withdrawal, with the promoted family's notice](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/kaipod-learning-demo/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser with Turbo] --> R[Rails app]
  R --> P[(PostgreSQL)]
  R --> Q[(Redis)]
  Q --> S[Sidekiq jobs]
  S --> P
  S -.->|optional| M[Model gateway]
  S --> Q
  R -->|live updates| B
```

## Stack

| Layer | Choice |
|---|---|
| App | Ruby 3.3, Rails 8.1, Puma |
| Screen | Pages built on the server, Turbo, one Stimulus controller |
| Data | PostgreSQL 17 |
| Jobs and live updates | Sidekiq and Action Cable on Redis |
| Tests | Minitest |

## Run it

Needs Ruby 3.3, Docker for the two databases, and the PostgreSQL client library.

```bash
docker run -d -p 127.0.0.1:5432:5432 -e POSTGRES_USER=app -e POSTGRES_HOST_AUTH_METHOD=trust postgres:17
docker run -d -p 127.0.0.1:6379:6379 redis:7
export PGHOST=localhost PGUSER=app
# give the database a few seconds to start, then:
bundle install
bin/rails db:prepare demo:reset
bin/rails test
bundle exec sidekiq &
bin/rails server -p 3000   # http://localhost:3000
```

## Technical details

- **Model:** off unless `LLM_GATEWAY_URL` is set. Only the first line of a reply is used. A notice is dropped if that line lacks the child's first name or is over 600 characters. An attendance sentence is dropped if it is over 300. Other names, and numbers written as words, are not checked.
- **Data:** one seeded school, shared by all visitors. **Reset demo data** restores it. So does a visit more than 30 minutes after the newest audit row, if there is more than one row; attendance marks write no audit row.
- **Billing:** after a sibling is withdrawn, running the same month again can fail, because a discounted charge changes under the same key.
- **Access:** there is no sign-in.
- **Phone apps:** `/configurations/ios_v1` serves a Hotwire Native path configuration. No phone app is included.
- **Tests:** they cover the rules, the waitlist, the audit chain, the jobs and the pages.
