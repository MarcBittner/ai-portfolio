# Claim Intake and Reserve Desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://claim-intake-reserve-desk-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Ruby 3.3](https://img.shields.io/badge/Ruby-3.3-CC342D?logo=ruby&logoColor=white)](https://www.ruby-lang.org/)
[![Rails 8.1](https://img.shields.io/badge/Rails-8.1-D30001?logo=rubyonrails&logoColor=white)](https://rubyonrails.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![React 18](https://img.shields.io/badge/React-18-20232A?logo=react&logoColor=61DAFB)](https://react.dev/)

A claims office gets loss reports by web form, email and phone. Someone retypes each one,
checks the policy, sets money aside and picks an adjuster. This app does that when a report is
clean, and hands it to a person with the reason when it is not. It then refuses a payment that
goes past the money set aside, and holds a large one until a second person approves.

**Live demo: [claim-intake-reserve-desk-demo.tanglement.dev](https://claim-intake-reserve-desk-demo.tanglement.dev)**

Every policy, person and report is invented.

![Eight claims opened, and four reports held with the reason for each](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claim-intake-reserve-desk/docs/main.webp)

## Try it

1. Press **Reset sample data**, then the button that reads "Process 12 new loss reports". **Claims opened** shows 8 and **Need a person** shows 4, each with its reason.
2. In the first held report change `HO-10321` to `HO-10488` and press **Run intake again**. It opens a ninth claim.
3. Under **Claims**, press the first claim number, then **Request payment**. The $12,000 is above the adjuster's own limit, so it reads "Awaiting approval".
4. Press **Approve**. It is refused, because nobody can approve their own request. Set **Acting as** to a supervisor and press **Approve** again. It reads "Issued".
5. Press **Request payment** once more. It is refused, because only $5,400.00 of the reserve is left.

## What it does

| Part | What it does |
|---|---|
| Totals | Reports waiting, claims opened, reports that need a person, reserves and money paid |
| Loss reports | Each report as received, with its claim or the reason it is held, and a box to correct it |
| Claims | Insured, adjuster, reserve, paid, and the next task with its date |
| Payment | Who is acting, the amount and the payee, with their limit shown |
| Diary and file history | Three dated tasks for each claim, and a line when the claim opens, a task is done, or a payment is asked for, approved or refused |

## Why it is built this way

- **A report that fails a check is held.** A missing field, an unreadable amount, an unknown policy, a lapsed term, an excluded cause or a likely duplicate holds the report. The screen says which one it was. The cause itself is a keyword match, and one keyword wins: "Hail broke the skylight and rain water came in" opens as a water claim.
- **The reserve cannot be overdrawn.** Every payment is checked on the server against what is left, and payments waiting for approval already count. Database writes run one at a time, so two requests at once cannot spend the same money.
- **Large payments need a second person.** The limit is the lower of two: that of the claim's adjuster and that of whoever is paying. Above it, someone else with a high enough limit has to approve. Each payment is checked alone, so two smaller ones are not added up.
- **A double click pays once.** Each payment request carries a key. A repeat with the same key gets the first payment back, and the database holds each key only once.
- **The list stays fast.** The board loads in the same number of queries for one claim or eight. A test fails if that changes.

![A payment approved by a supervisor, then a second one refused because the reserve is too low](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/claim-intake-reserve-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[React page] --> R[Rails JSON API]
  R --> L[Report reader] --> I{Coverage and duplicate rules}
  I -->|clean| C[Claim, reserve, adjuster, tasks] --> D[(SQLite)]
  I -->|problem| H[Held for a person] --> D
  R --> P{Payment rules} -->|within limits| D
  P -->|above limit| W[Waits for approval] --> D
```

## Stack

| Layer | Choice |
|---|---|
| Server | Ruby 3.3, Rails 8.1 as a JSON API, Puma |
| Data | SQLite, with money stored as whole cents |
| Page | TypeScript, React 18, Vite |
| Tests | Minitest and Vitest, and a Brakeman security scan |

## Run it

Needs Ruby 3.3 and Node 22. Run from this folder.

```bash
cd web
npm ci
npm test
npm run build
cd ..
bundle install
bin/rails db:schema:load db:seed
bin/rails test
bin/rails server   # http://localhost:3000
```

## Technical details

- **Report format:** a report is lines such as `Policy: HO-10231`. Free text without those labels is held.
- **Reserve:** the estimate less the deductible, and never more than the policy limit.
- **Adjuster:** licensed in the policy's state, and with the fewest claims among those.
- **Duplicates:** the same policy and cause, with loss dates no more than one day apart.
- **Privacy:** there is no sign-in, and every visitor sees the same data, so type nothing personal into a report. **Reset sample data** brings the samples back.
- **Claim numbers:** they keep counting up after a reset.
- **Tests:** intake, reserves, licences, bad input, payment limits, approvals, repeated requests, and the query count.
- **Not included:** sign-in (you choose who you act as), document upload, and sending mail or money.
