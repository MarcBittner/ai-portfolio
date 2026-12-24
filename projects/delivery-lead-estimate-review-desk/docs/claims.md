# Claims

Run on a copy of the folder outside the repository: `bin/rails server` (PORT=8300, and 8302 with `LLM_GATEWAY_URL` set to a small stand-in endpoint on 8301), driven with Chromium.

- "One task moves from Ben to Ana." | app/services/planner.rb:49 | pressed Rebalance the week: Moves showed only T1, Ben to Ana
- "Eli is still at 120%." | app/services/planner.rb:65 | pressed Rebalance the week: "Eli is still at 120% (36.0 of 30 h)"
- "Under Quote the next engagement, all items start ticked: 66.3 days at 50% confidence and 70.7 at 80%, against a budget of 60." | app/services/rom.rb:19 | loaded the page: "66.3 days" and "70.7 days", budget 60
- "It now reads 47.3 and 50.8 days, "defensible"." | app/services/rom.rb:40 | ran Rom.estimate without report and migrate: 47.3, 50.8, defensible
- "Findings and verdicts come from rules." | app/services/review.rb:35 | pressed all four Review buttons with no model; with a stand-in model the findings and verdict stayed the same
- "The sign-in pull request is not marked as touching auth, because its paths lack that word." | app/services/review.rb:9 | Review PR-43 showed two findings, none about auth
- "A model note is shown only if it contains each finding label's first two words as text, punctuation included." | app/services/review.rb:77 | stand-in replied "Looks fine.": rule-written note with "left out a finding"; replied a note denying each finding: shown as the model's note
- "The model is not sent the diff." | app/services/review.rb:71 | read the stand-in's request log: system line and prompt with Cy, PR-42 and four labels, no diff; header X-Visitor-Id 127.0.0.1
- "The review works without a model." | app/services/gateway.rb:10 | no variable: rule-written; stand-in returned a JSON list: rule-written; stand-in returned 8,000 extra characters: HTTP 500 CookieOverflow (stated as the limit)
- "if you untick all items and recompute, the page counts all of them again." | app/controllers/desk_controller.rb:5 | unticked all seven, pressed Recompute: 66.3 and 70.7 days again
- "A file the test pattern recognises counts, related or not." | app/services/review.rb:39 | ran Review.findings with lib/a.ex and test/zzz_test.exs: no tests finding
- "Other secrets pass." | app/services/review.rb:9 | ran Review.findings on `@api_key "..."`, a short password and an AKIA string: none reported
- "each item's mean is (best + 4 x likely + worst) / 6." | app/services/rom.rb:20 | read the formula

## Run

- Run it block: `bundle install`, `bundle exec rails test` (7 runs, 0 failures), `bundle exec rails eval` (4/4 and 2/2), `bin/rails server` with PORT set, on the copy.
- Try it steps 1 to 5: driven in Chromium or checked with the same functions the page calls (step 3 numbers).

## Not run

- The live address: this session's network refuses the host.
- `docker build`: not run; the README does not print it.
- A real model: only a stand-in endpoint was used.

## Pictures

- pending: docs/main.webp and docs/after.webp

## Unsure

- None.
