# delivery-lead-estimate-review-desk

A desk for the person who leads delivery on a client project: keep a team of mixed skill on track for the client's milestones, give sales an estimate you can defend, and review pull requests where a coding assistant wrote the first draft. A small Ruby on Rails app with synthetic data.

Live: https://delivery-lead-estimate-review-desk-demo.tanglement.ai

## What to try (about three minutes)

1. **Rebalance the week.** Five people (senior, mid and junior developers, a designer, a QA analyst) carry nine tasks. One developer is over capacity, a junior owns work that needs a senior, and QA is over capacity with nobody else to take it. The rebalance moves work only to someone with the skill for it, flags the pairing, and says plainly what it cannot fix.
2. **Quote the next engagement.** Seven scope items each have a best, likely and worst case. The page shows the total at 50% and 80% confidence against the budget and the weeks available, lists the open questions behind the wide ranges, and says which optional items to drop to fit. Untick items and recompute.
3. **Review the AI-assisted pull requests.** Four sample PRs. One has a hard-coded key and undisclosed AI use, one adds a dependency and no tests. Each gets a verdict from rules and a short mentoring note for the author.

## Why it is built this way

- **Capacity uses skill, not headcount.** The same task takes a junior longer, so load is task hours times the owner's speed, and work is never moved to someone below the level it needs.
- **An estimate is a range with a confidence.** Quote the 80% figure when the 50% figure fits but the 80% does not; never hide the wide items.
- **Code reviews, the model mentors.** Findings come from rules. A model may word the note, and if its note leaves out a finding the page shows the rule-written note and says so.

## Run it

```
docker build -t delivery-lead-estimate-review-desk .
docker run -p 8080:8080 delivery-lead-estimate-review-desk
```

Tests and labelled cases: `bundle install && RAILS_ENV=test bundle exec rails test && RAILS_ENV=test bundle exec rails eval`.

## Technical details

- Ruby 3.3, Rails 8.1, Puma, no database: all state is derived from the synthetic data on each request. One container, non-root; health at `GET /health`.
- `app/services/planner.rb` (load, rebalance, pairing), `rom.rb` (three-point estimate, sum of variances, 80% at +0.84 sd, cut-to-fit), `review.rb` (findings and verdicts for Elixir, Ruby and Flutter paths), `eval_set.rb` (labelled cases).
- Estimate assumes independent items; correlated risk would widen the range.
- `LLM_GATEWAY_URL` points at an OpenAI-compatible endpoint. Without it, or when it is busy, the note is rule-written.
