# fund-flyer-claim-review-rails

AI can write more marketing than a compliance team can read. For an asset manager, each sentence of a flyer has to be checked against the firm's marketing policy, a person has to decide on every flag, and later someone has to show who approved what and why. This app does that as a Ruby on Rails service: each claim is checked against a policy, each flag cites the rule it breaks, a reviewer decides, a model can propose compliant wording, and every step lands in an audit trail.

**Live:** https://fund-flyer-claim-review-rails.demo.tanglement.ai (all firms, funds and rules are fictional).

![A flyer under review, with a flagged claim citing its rule](docs/screenshot.png)

## Try it (about three minutes)

1. **The page opens on a retail flyer** with five flagged claims. Each one shows the rule number, the rule, and the words that triggered it.
2. **Press *Approve flyer* straight away.** Sign-off is blocked and the attempt is recorded.
3. **Try *Waive with reason* on claim 2**, the guaranteed payments. That rule cannot be waived.
4. **Fix each claim:** accept the suggested wording, remove it, or write your own. New wording is checked before it is accepted.
5. **Approve.** The final text is locked, and the audit trail shows who did what.
6. **Run the evaluation** to see how often each rule is caught, including two violations the checks miss.

*Ask the model for wording* has a real model propose a replacement sentence. It is shown as rejected if it still breaks a rule or adds a number that was not in the original.

## Why it is built this way

- **Code decides, the model proposes.** Flags and sign-off come from checks that give the same answer every time.
- **Every flag cites its rule.** A reviewer, and later an examiner, can see why a sentence was stopped.
- **Some rules cannot be argued with.** A promised result can be rewritten or removed, never waived.
- **The finished flyer is checked again.** Removing one sentence can take away wording another one relied on.
- **The audit trail is hash-chained.** Changing an old entry breaks every check after it.

## Technical details

Ruby 3.3, Rails 8.1 in API mode, ActiveRecord with SQLite (the schema uses no SQLite-only types, so the same models run on PostgreSQL), Puma. The page is one static HTML file with plain JavaScript calling the JSON API. Reviews are stored in the database and the oldest are pruned after 300; the database resets when the container restarts.

| Path | What it does |
|---|---|
| `app/services/policy.rb` | The fictional policy (eight rules) and the claim-by-claim checks |
| `app/models/review.rb` | Decisions, sign-off gate, hash-chained audit log, row lock per decision |
| `app/services/llm.rb` | Model call and the checks on its answer |
| `app/services/evaluation.rb` | Labelled sentences, per-rule precision and recall, regression gate |
| `app/controllers/reviews_controller.rb` | JSON API |

```bash
cd projects/fund-flyer-claim-review-rails
bundle install
RAILS_ENV=test bin/rails test
RAILS_ENV=test bin/rails db:schema:load eval   # exit 1 if a rule drops below its baseline
bin/rails db:schema:load && bin/rails server   # http://127.0.0.1:3000
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to enable *Ask the model for wording*.
