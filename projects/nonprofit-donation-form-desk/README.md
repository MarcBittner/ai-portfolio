# Nonprofit donation form desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://nonprofit-donation-form-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Ruby 3.3](https://img.shields.io/badge/Ruby-3.3-CC342D?logo=ruby&logoColor=white)](https://www.ruby-lang.org/)
[![Rails 8.1](https://img.shields.io/badge/Rails-8.1-D30001?logo=rubyonrails&logoColor=white)](https://rubyonrails.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-336791?logo=postgresql&logoColor=white)](https://www.postgresql.org/)

A nonprofit loses trust when a donor is charged twice, or when its totals do not add up. This
donation form takes one-time and recurring gifts, and a donor whose connection drops can press
the button again without paying twice.

**Live demo: [nonprofit-donation-form-desk-demo.tanglement.dev](https://nonprofit-donation-form-desk-demo.tanglement.dev)**

The steps below work on a local copy.

The food bank and its supporters are invented, and no money moves.

![The donation form with a campaign, amounts and donor fields](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/nonprofit-donation-form-desk/docs/main.webp)

## Try it

Start the app first (see Run it), then open it in a browser.

1. Leave the fields empty and press the button that starts with "Give". **Name** and **Email** say what is wrong and the cursor moves to **Name**.
2. Fill in both, set **Card** to **Test card that charges, then the connection drops**, and give. Press **Try again**: one receipt, with "Charges for this request: 1".
3. Set **Card** to **Test card that approves**, choose **Monthly** and give. Open **Change or cancel this gift**, enter a new amount, press **Change amount**, then press **Cancel this gift**.
4. Give monthly twice in a row with another email. The second time the form says that email already gives monthly, and offers **Give once instead**.
5. Open **Nonprofit view**. Switch between **Joined query** and **N+1 version** and compare the SQL statement counts.

## Screens

| Screen | What it does |
|---|---|
| Donation form | Campaign, how often, amount, donor details, card fee choice and a test card |
| Change amount | New amount or cancellation for a recurring gift, from the link on its receipt |
| Nonprofit view | Raised, goal and supporters per campaign, and one report built two ways |

## Why it is built this way

- **A retry of the same gift is not charged again.** A freshly loaded page sends a request key, and the database holds it under a unique index. The limit: a reload, or a changed email, amount, frequency or fee choice, starts a new key.
- **One active plan per donor, campaign and frequency.** A partial unique index holds it, so two requests arriving together leave one plan. The limit: a donor is one email address, so a second address can start a second plan.
- **The report's two versions are compared by a test.** The joined query and the N+1 version must give equal rows, with one statement for the first. The limit: the report lists the first 25 supporters.

![The nonprofit view with campaign totals and the query comparison](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/nonprofit-donation-form-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  F[Donation form script] -->|gift and request key| C[Rails controller]
  C --> P[Donation processor]
  P --> D[(PostgreSQL)]
  V[Nonprofit view] --> Q[Query report] --> D
  M[Change or cancel page] --> D
```

## Stack

| Layer | Choice |
|---|---|
| Server | Ruby 3.3, Rails 8.1, Active Record, ViewComponent |
| Page | A JavaScript module without a framework, and a Turbo frame for the report |
| Database | PostgreSQL |
| Tests | Minitest with fixtures |

## Run it

You need Ruby 3.3 and a running PostgreSQL, with a superuser role: the tests need one to load their data. Set
`PGHOST` and `PGUSER`, and a password variable if your server asks for one.

```sh
export PGHOST=localhost PGUSER=app
bundle install
bin/rails db:prepare
bin/rails runner 'DemoData.reset!'
bin/rails test
bin/rails server
```

Then open http://localhost:3000.

## Technical details

- **Amounts.** A gift is $1 to $25,000. The fee model is 2.9% plus 30 cents.
- **Constraints.** On each donation the database also checks that the amount is at least $1 and that total equals amount plus fee.
- **Without JavaScript.** Changing or cancelling a gift uses ordinary Rails forms. The donation form itself needs JavaScript and says so.
- **Data.** Invented campaigns, supporters and past gifts. **Reset demo data** in the footer restores them for everyone using that copy.
- **Tests.** Cover a repeated request, a lost response, a reused key, a declined card, a duplicate monthly plan, a wrong total and missing fields.
- **Not included.** A payment processor, webhooks, receipt emails, or running recurring charges on a schedule.
- **Privacy.** Saying that an email already has a recurring gift reveals that fact. A real form would send a sign-in link instead.
