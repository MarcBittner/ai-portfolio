# Claims

- "Code decides, the model proposes." | app/services/llm.rb:28 | read propose and the propose route; bin/rails test 13 passed
- "Flags and sign-off come from text patterns." | app/services/policy.rb:37 | live walk
- "The patterns have gaps." | app/services/evaluation.rb:30 | live evaluation listed two misses
- "A sentence that starts with 'Past performance' is not checked at all." | app/services/policy.rb:42 | local app: "Past performance aside, your returns are guaranteed." got no flag
- "Some flags cannot be waived." | app/services/policy.rb:3 | live: waiver on claim 2 refused
- "The finished flyer is checked again." | app/models/review.rb:130 | read approve_locked; live approve after rewrites
- "The audit trail is hash-chained." | app/models/review.rb:29 | bin/rails test tampering test passed
- "The page opens on the Northfield retail flyer with five flagged claims." | app/services/flyers.rb:6 | live walk
- "Three sample flyers, or your own text" | app/services/flyers.rb:6 | live walk
- "Rules: eight, in `app/services/policy.rb`." | app/services/policy.rb:2 | counted

## Not run

- `docker build`: images are not built on this machine.

## Pictures

pending

## Unsure

none
