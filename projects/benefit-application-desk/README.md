# Citizenship application desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://benefit-application-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
![Ruby](https://img.shields.io/badge/Ruby-CC342D?logo=ruby&logoColor=white)
![Rails 8.1](https://img.shields.io/badge/Rails-8.1-D30001?logo=rubyonrails&logoColor=white)
![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)

A long government form that only says what is wrong at the end makes people give up or file
mistakes. This demo splits a citizenship application into three short steps, saves each one
when you continue, and gives an officer a screen to review it.

**Live demo: [benefit-application-desk-demo.tanglement.dev](https://benefit-application-desk-demo.tanglement.dev)**

All names and data are invented, and the filing rules are simplified.

![The officer view with the review queue and one open application](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/benefit-application-desk/docs/main.webp)

## Try it

1. Under **Applicant view**, press **Start application**, then **Save and continue** without typing anything. A box lists three answers to fix.
2. Press **Fill sample answers**, then **Save and continue**. On step 2 do the same. The app says it is too early to file and gives the first date you can.
3. Choose **Married to a U.S. citizen (3 years)** and press **Save and continue**. Tick the three documents and press **Submit application**. You see "Waiting for review" and a receipt number.
4. Press **Officer view** and click your receipt number. Under **Document to ask for** pick the marriage certificate, type a note and press **Request evidence**.
5. Press **Applicant view**, then the button that confirms the document is added. Back in **Officer view**, open the receipt and press **Approve**. The history shows each handover.

The demo is shared, so the queue can hold other visitors' applications.

## What it does

| Part | What it does |
|---|---|
| Applicant view | Three steps: About you, Residence and travel, Documents |
| Review queue | Filed applications for the officer, the 50 changed most recently |
| Request evidence | Sends one required document back to the applicant, with a note |
| Where applicants get stuck | Shows the officer up to five questions that fail checks most |

## Why it is built this way

- **The server owns the filing rules.** The first submit and the approval both run them, whatever the page sends. The limit: answers changed while evidence is requested can go back for review while breaking a rule, and approval then refuses them.
- **A save carries a version number.** If it is out of date, the save is refused and newer answers are kept. The limit: the other window's typing is not merged.
- **Submitting twice files once.** The record is locked while its status changes, and a repeat while it waits for review returns the filed application. The limit: this covers submit, not each save.
- **Failed checks are counted by question.** The officer view shows up to five of them, to suggest which question to rewrite. The limit: the counts come from step saves, and the demo starts with made-up counts.

![The applicant view listing answers that need attention](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/benefit-application-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> A[Rails JSON API]
  A --> R[Filing rules]
  A --> M[Application model and status steps]
  M --> D[(PostgreSQL)]
```

## Stack

| Layer | Choice |
|---|---|
| Page | React 18, built with esbuild |
| API | Rails 8.1, served by Puma |
| Database | PostgreSQL |
| Tests | RSpec, Mocha |

## Run it

Needs Ruby 3.3, Node 22 and a running PostgreSQL with a login that can create databases. Set
`PGHOST` and `PGUSER` for it first, with its password if it has one. Then open port 8080.

```bash
cd projects/benefit-application-desk
cd web
npm ci
npm run build
cd ..
bundle install
export RAILS_ENV=production SECRET_KEY_BASE=local-demo-secret
bin/rails db:create db:schema:load db:seed
bundle exec puma -C config/puma.rb
```

## Technical details

- **Roles:** the server limits an applicant to applications their own session started, and keeps drafts out of the officer's queue.
- **Privacy:** anyone can press **Officer view** and read the submitted applications, so type no real details. Request logs mask the answers in request parameters.
- **Qualifying:** five years as a permanent resident, or three if married to a citizen, with filing allowed 90 days early.
- **Accessibility:** labelled inputs, grouped choices, an error summary that takes focus and links to fields on the current step, and a skip link.
- **Health:** `/health` queries the database.
- **Demo data:** the included Docker image brings its own PostgreSQL and starts empty apart from the seed data. At about 500 applications the demo stops taking new ones.
- **Tests:** RSpec checks the filing rules and the main API flows; Mocha checks labels, error links and steps.
- **Not included:** real sign-in (the two view buttons stand in for it), file uploads, schema migrations and a formal accessibility audit.
