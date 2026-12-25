# Team week, estimate and pull request review desk

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://delivery-lead-estimate-review-desk-demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Ruby 3.3](https://img.shields.io/badge/Ruby-3.3-CC342D?logo=ruby&logoColor=white)
![Rails 8.1](https://img.shields.io/badge/Rails-8.1-D30001?logo=rubyonrails&logoColor=white)
![Puma](https://img.shields.io/badge/Puma-server-555555)

A person who leads delivery on a client project has to keep the team's week workable,
give sales an estimate, and review code that a coding assistant helped write.
This one-page app works through all three on a sample team.

**Live demo: [delivery-lead-estimate-review-desk-demo.tanglement.ai](https://delivery-lead-estimate-review-desk-demo.tanglement.ai)**

The project, people and pull requests are invented.

![The desk with the team week, the estimate and the pull requests](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/delivery-lead-estimate-review-desk/docs/main.webp)

## Try it

1. Press **1 · Rebalance the week**. One task moves from Ben to Ana. A pairing warning names Cy, a junior holding senior work. Eli is still at 120%.
2. Under **Quote the next engagement**, all items start ticked: 66.3 days at 50% confidence and 70.7 at 80%, against a budget of 60.
3. Untick **Reporting dashboard** and **Legacy data migration**, then press **2 · Recompute estimate**. It now reads 47.3 and 50.8 days, "defensible".
4. Press "Review PR-42". The verdict is "Blocked" with four findings and a note for the author.
5. Press "Review PR-44". It reads "Ready to merge".

## What it does

| Part | What it does |
|---|---|
| Team week | Shows load per person against capacity and moves tasks off people who are over |
| Estimate | Adds best, likely and worst cases into totals at 50% and 80% confidence, and lists open questions |
| Pull request review | Gives each of four sample pull requests a verdict, any findings and a note |
| Labelled checks | Compares review findings and two estimate verdicts with expected answers on each page load |

Planned hours are a task's base hours times its owner's speed factor. A task moves only to
a person in the same role, at the level it needs or higher, who stays within capacity.
If the estimate does not fit, the page suggests dropping ticked optional items, widest range first.

## How the AI is kept honest

A model is optional. Its one job is to word the note for the author.

- **Findings and verdicts come from rules.** `review.rb` reads file paths, line counts, the AI flags and the diff text. The limit: the rules are narrow. The sign-in pull request is not marked as touching auth, because its paths lack that word.
- **A model note is shown only if it contains each finding label's first two words as text, punctuation included.** Otherwise the rule-written note appears. The limit: meaning is not checked, so a note that denies the findings passes.
- **The model is not sent the diff.** The request carries the author's name, the pull request number and the finding labels. The limit: it also sends the visitor's network address, as `x-visitor-id`.
- **The review works without a model.** With no `LLM_GATEWAY_URL`, or a failed call, the note is rule-written. The limit: some replies, such as a very long one, make the page return an error.

![The verdict, findings and note for the blocked pull request](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/delivery-lead-estimate-review-desk/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[Browser] --> C[Rails DeskController]
  C --> P[Planner: team week]
  C --> R[Rom: estimate]
  C --> V[Review: findings and note]
  C --> E[EvalSet: labelled checks]
  V -.optional.-> M[Chat completions endpoint]
```

## Stack

| Layer | Choice |
|---|---|
| App | Ruby 3.3, Rails 8.1, server-rendered ERB |
| Server | Puma |
| Data | In the service files, no database |
| Model | Optional, over a chat completions request |
| Tests | Rails test runner and a `rails eval` task |

## Run it

Uses Ruby 3.3 and Bundler. Then open http://localhost:3000.

```bash
cd projects/delivery-lead-estimate-review-desk
bundle install
bundle exec rails test
bundle exec rails eval
bin/rails server
```

To try a model, set `LLM_GATEWAY_URL` to the address of an endpoint that serves `/v1/chat/completions`.
The app sends it no API key and no model name.

## Technical details

- **Page state:** a rebalance view or your ticks do not carry over to a pull request review.
- **Ticks:** if you untick all items and recompute, the page counts all of them again.
- **Estimate method:** each item's mean is (best + 4 x likely + worst) / 6. The 80% figure adds 0.84 standard deviations and treats items as independent. It is turned into weeks at 11 person-days a week, with 6 weeks available.
- **Review rules:** `.ex`, `.exs`, `.rb` or `.dart` code with no recognised test file among the changes, more than 400 lines, a change to `mix.exs`, `Gemfile` or `pubspec.yaml`, undisclosed AI use, and paths containing `payment`, `auth`, `migrat` or `permission`. A file the test pattern recognises counts, related or not.
- **Secret check:** it matches `sk_live_` and some quoted values given to a name such as password or token. Other secrets pass.
- **Privacy:** there is no sign-in. The request log and the model call both see the visitor's address.
- **Data:** five people, nine tasks, seven scope items and four pull requests, all fixed in code. You cannot enter your own.
- **Health:** `GET /health` returns a status of ok.
- **Not included:** saved plans, a database, links to a code host or a task tracker.
