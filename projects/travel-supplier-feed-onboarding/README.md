# Taking in supplier commission statements

[![run it locally](https://img.shields.io/badge/run_it-locally-1f6feb)](#run-it)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Ruby](https://img.shields.io/badge/Ruby-CC342D?logo=ruby&logoColor=white)](https://www.ruby-lang.org/)
[![Rails 8.1](https://img.shields.io/badge/Rails-8.1-D30001?logo=rubyonrails&logoColor=white)](https://rubyonrails.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)

A travel agency gets commission statements from many suppliers, each laid out differently.
Someone has to work out which column is which, load the lines and prove the totals match. This
app proposes the column mapping, lets a person correct it, and shows what was rejected and why.

No live demo is running at present. The suppliers, travelers and amounts are invented.

![An imported statement with its totals and rejected lines](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/travel-supplier-feed-onboarding/docs/main.webp)

## Try it

1. Leave the hotel feed selected and press **Propose mapping**. Each field is tagged with who chose its column.
2. Press **Run import**. On a fresh start, with the rules' mapping, you see 4 new bookings, 4 rejected of 8 lines, and totals that reconcile.
3. Pick the tour operator feed, press **Propose mapping**, then **Run import**. It shows a hold, because the statement total is 15.00 off.
4. Open **Ops monitor** for counts and events, and **Mapping eval** for the score of the plain rules.

## What it does

| Part | What it does |
|---|---|
| Import | Pick a feed, review the mapping, run the import and read the result |
| Ops monitor | Counts of imports, bookings and errors, reject reasons and recent events |
| Mapping eval | Scores the header rules on labelled column sets |

## How the AI is kept honest

- **The model's column picks are checked.** A pick has to be a column of this feed and not already used, and header rules fill a field whose column is still free. The limit: a real but wrong column passes, so a person should look.
- **A bad line is set aside with its reason.** Missing references, unreadable amounts or dates and negative or oversized commissions are rejected, as is a repeat of an accepted reference. The limit: a reference saved earlier is skipped, not updated.
- **The statement total has to be explained.** Accepted commission plus commission on rejected lines is compared with the supplier's total. The limit: the screen says hold on a gap, but the accepted lines are saved anyway.
- **The finance note is checked for numbers.** The digits in a model note are compared with the importer's figures, and an unknown figure such as 4999 brings back a fixed template. The limit: a true figure in the wrong place, signs, leading points, words, other digit scripts and endings such as k get through.

![The mapping eval table](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/travel-supplier-feed-onboarding/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  U[Browser] --> C[Rails controllers]
  C --> P[MappingProposer]
  P -.optional.-> G[Model gateway]
  P --> V[MappingValidator]
  C --> I[Importer]
  I --> D[(SQLite)]
  C --> N[FinanceNote]
  N -.optional.-> G
```

## Stack

| Layer | Choice |
|---|---|
| Language | Ruby 3.3 |
| Framework | Rails 8.1 with Turbo and Stimulus |
| Database | SQLite through Active Record |
| Tests | Minitest |
| Packaging | Dockerfile |

## Run it

You need Ruby 3.3 and Bundler. From this folder:

```sh
bundle install
bin/rails db:prepare
bin/rails test
bin/rails eval
bin/rails server -p 8080
```

Then open http://localhost:8080.

## Technical details

- **Model.** Set `LLM_GATEWAY_URL` to turn it on. The mapping request holds the column names and the first row. Without a model, the header rules fill the mapping.
- **Eval.** The rules score 40 of 42 fields. They miss the reference and date columns on the hard set. The gate is 40.
- **Money and dates.** Amounts are stored as cents. US, ISO and dotted European dates are read.
- **Privacy.** The sample rows are invented. There is no sign-in.
- **Tests.** They cover number and date reading, mapping checks, the sample statements, a repeated import and the page flow.
- **Not included.** Uploading your own file, currency conversion and posting to a ledger.
