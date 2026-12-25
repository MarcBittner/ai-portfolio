# Microschool Operations Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://microschool-ops-rails.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Ruby](https://img.shields.io/badge/Ruby-CC342D?logo=ruby&logoColor=white)
![Ruby on Rails](https://img.shields.io/badge/Rails-CC0000?logo=rubyonrails&logoColor=white)
![Hotwire](https://img.shields.io/badge/Hotwire-Turbo_and_Stimulus-000000)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-DC382D?logo=redis&logoColor=white)

A microschool's small staff handles enrollment, attendance and family billing themselves.
This app flags each application against the school's rules, takes attendance on one screen,
and bills families from a ledger.

**Live demo: [microschool-ops-rails.demo.tanglement.ai](https://microschool-ops-rails.demo.tanglement.ai)**

The school, families and children are invented.

![Applications in review with the rules each one triggers](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/microschool-ops-rails/docs/main.webp)

## Try it

The demo has no reset button, so an earlier visitor may have changed what you see.

1. On Enrollment review, open Priya Raman and press the button that starts with "Approve for". It is refused while R3 and R4 are open.
2. Open Maya Okafor: the full cohort has no waiver. Open Theo Lindqvist and type a reason of 12 letters or more: the waive button turns on.
3. Open Jonah Weiss, who has no flags, and approve. The seat count for Makers goes up.
4. On **Attendance**, press **Late** for a student. A background job writes the student's weekly note, and it appears on the page.
5. On **Family billing**, press **Run monthly invoices** twice: the second run creates no new charges. Post a payment, type the same amount again with the same key, and press **Post payment**: it is recognised as a replay.

## Screens

| Screen | What it does |
|---|---|
| Winter 2027 applications | Applications, their flags, and waive, mark records received, waitlist, decline or approve |
| Attendance | Present, late or absent for each enrolled student, with the weekly note |
| Family billing | Monthly invoice run, balances and payments |
| Audit trail | The latest entries and a check of the chain |

## How the AI is kept honest

- **A model's note is checked for digits.** One line of the reply is kept unless it is empty, holds a run of the digits 0 to 9 that the attendance facts lack, or passes 300 characters. Then the plain template is used. The limit: numbers written as words, or swapped between present and absent, would pass.
- **Code raises the flags and approval waits for them.** Approval is refused while a flag is open. The limit: there is no sign-in, and one fixed director name is recorded.
- **A payment key credits once.** The same key for the same family and amount is treated as a replay. The limit: a new key for the same money credits again.
- **Audit entries are chained with SHA-256.** The page recomputes the hashes in order. The limit: the time is not part of the hash, the hashed fields are joined by a mark that their text can also hold, and cutting the newest entries would pass.

![The family billing screen after an invoice run](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/microschool-ops-rails/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser with Turbo] --> R[Rails app]
  R --> D[(PostgreSQL)]
  R --> Q[(Redis)]
  Q --> W[Sidekiq worker]
  W --> D
  W -->|optional| M[Model endpoint]
  W -->|updates| Q
  Q --> R
  R -->|Turbo Streams| B
```

## Stack

| Layer | Choice |
|---|---|
| App | Ruby on Rails with Turbo, Stimulus and importmap |
| Database | PostgreSQL |
| Jobs | Sidekiq on Redis |
| Server | Puma |
| Tests | Rails tests |

## Run it

Needs Ruby 3.3, PostgreSQL and Redis running locally. Run these from `projects/microschool-ops-rails`, then open http://localhost:8080. Set `PGHOST` and `PGUSER` to your own server. Loading the sample data fails when it is Monday, Tuesday or Wednesday in Pacific time.

```bash
bundle install
export PGHOST=localhost PGUSER=postgres
bin/rails db:setup
bin/rails test test/models test/jobs
bin/rails server -p 8080
```

In a second terminal, from the same folder, start the worker:

```bash
PGHOST=localhost PGUSER=postgres bundle exec sidekiq
```

## Technical details

- **Rules:** R1 full cohort, R2 age band, R3 records missing, R4 unpaid balance. R2 and R4 can be waived with a reason. R3 clears when records are marked received.
- **Billing:** for a month with no charges yet, the invoice run gives a second child in a family a sibling discount. Charges carry a unique key for the month and enrollment.
- **Model:** set `LLM_GATEWAY_URL` to the base address of a chat completions service; the app adds `/v1/chat/completions` and sends no key or model name. Without it the note is the template.
- **Native:** the layout hides its navigation in a Turbo Native web view, and `/configurations/ios_v1` serves a path configuration. No native app is here.
- **Tests:** model and job tests load the sample data, so they fail on those three days. The integration tests in `test/integration` fail as written, because a test helper hides a Rails method.
- **Not included:** sign-in, payment processing and sending email.
