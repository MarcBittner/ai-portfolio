# Fund flyer claim review

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://fund-flyer-claim-review-rails.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Ruby 3.3](https://img.shields.io/badge/Ruby-3.3-CC342D?logo=ruby&logoColor=white)](https://www.ruby-lang.org/)
[![Rails 8.1](https://img.shields.io/badge/Rails-8.1-D30001?logo=rubyonrails&logoColor=white)](https://rubyonrails.org/)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org/)

An investment firm can now write more marketing than its compliance team can read, and a
wrong sentence in a fund flyer is a real problem. This app checks a flyer sentence by sentence,
has a person decide on each flagged sentence, and records who decided what.

**Live demo: [fund-flyer-claim-review-rails.demo.tanglement.ai](https://fund-flyer-claim-review-rails.demo.tanglement.ai)**

The firms, funds and rules are invented.

![A flyer under review with each flagged sentence citing its rule](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fund-flyer-claim-review-rails/docs/main.webp)

## Try it

1. The page opens on the Northfield retail flyer with five flagged claims. Press **Approve flyer** straight away: sign-off is blocked and the attempt is recorded.
2. On claim 2, the guaranteed payments, press **Waive with reason**. It is refused.
3. On each flagged claim, press **Accept wording** to take the suggested text, or press **Remove claim**.
4. Press **Approve flyer** again. The approved text appears and the audit trail lists the steps.
5. Press **Run the evaluation** to see how often each rule is caught on labelled sentences, with the misses shown.

## What it does

| Part | What it does |
|---|---|
| Pick a flyer | Three sample flyers, or your own text |
| Review | Flags with rule numbers; rewrite or remove each flagged claim, or waive it where the rules allow; then approve |
| Audit trail | Time, who, action and a hash for each logged step |
| How good are the checks? | Score per rule on labelled sentences |

## How the AI is kept honest

- **Code decides, the model proposes.** Flags and sign-off come from text patterns. **Ask the model for wording** only returns suggested wording, shown as rejected if the checks find a broken rule. A digit check also catches some new numbers.
- **The patterns have gaps.** The evaluation shows two violations they miss. A sentence that starts with "Past performance" is not checked at all.
- **Some flags cannot be waived.** These are promised results, gross without net, a missing past-performance statement and hypothetical returns.
- **The finished flyer is checked again.** Removing one sentence can take away wording another one relied on.
- **The audit trail is hash-chained.** Someone who can rewrite the database can still hide a change.

![The approved text and the audit trail](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/fund-flyer-claim-review-rails/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  B[HTML page] -->|JSON| C[Rails API controller]
  C --> R[Review: decisions, sign-off, audit]
  R --> P[Policy checks]
  R --> D[(SQLite)]
  C -.->|optional| L[Model gateway]
  L -.-> R
```

## Stack

| Layer | Choice |
|---|---|
| Server | Ruby 3.3, Rails 8.1 in API mode, Puma |
| Data | ActiveRecord with SQLite |
| Screen | One HTML page with an inline script |
| Tests | Minitest, plus the evaluation gate |

## Run it

Needs Ruby 3.3 and Bundler.

```bash
cd projects/fund-flyer-claim-review-rails
bundle install
RAILS_ENV=test bin/rails test
RAILS_ENV=test bin/rails db:schema:load eval
bin/rails db:schema:load && bin/rails server
```

Then open http://127.0.0.1:3000 in a browser. The second test command exits with an error if a rule's score drops below its baseline.

## Technical details

- **Rules:** eight, in `app/services/policy.rb`.
- **Model:** set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway that needs no API key and no model name. Without it the button says no model is set up.
- **Limits:** pasted text is at most 3000 characters. A waiver needs a written reason of at least 15 characters.
- **Reviewer:** a typed name with no sign-in.
- **Storage:** reviews are in the database, and the oldest are removed past 300. The Docker start command reloads the schema, which empties it.
- **Concurrency:** each decision and sign-off runs in a locked database transaction.
- **Not included:** user accounts, real firm policy, or file uploads.
