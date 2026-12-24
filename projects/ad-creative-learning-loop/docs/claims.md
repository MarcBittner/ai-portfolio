# Claims

- "Code picks what to test, the model only writes the words." | src/planner.ts:45 | read writeBatch: slots come from planBatch, the reply only fills text; tsx probe with approved lesson
- "Once a hook lesson in favour is approved, two ads use what worked." | src/planner.ts:59 | planBatch with one approved offer lesson gave offer, offer, problem (explore)
- "Model lines are checked before they run." | src/agent.ts:135 | probe checkVariant: 4.9, SPF 50, "reef safe", "!", 126 characters rejected; "water proof", "80 stars", "Five stars" passed
- "The check looks at numbers against the brand facts and quotes, a list of banned phrases, exclamation marks, length and some signs of copied instructions." | src/variant.ts:18 | probe and tests/core.test.ts (13 pass); live demo rejected lines for an exclamation mark
- "One lucky ad does not become a lesson." | src/learn.ts:60 | tests/core.test.ts "no lesson from a single ad"; live demo had none after batch 1
- "A lesson needs two ads on each side, a gap of 1.2 times either way, and each ad in the group on the same side of the others' median." | src/learn.ts:64 | read the rule; lessons after batch 2 showed 2 ads vs 4
- "A person decides what is remembered." | src/agent.ts:62 | probe: approved lesson in prompt, rejected one not; the Fast button approves on the visitor's press
- "The prompt's list of lessons and the planner take approved lessons only." | src/planner.ts:46 | probe buildPrompt with one approved and one rejected lesson
- "It still works without a model." | src/agent.ts:126 | tests/core.test.ts "model down falls back to templates and says so"
- "This app writes three ads at a time for a brand, scores them against simulated results, and proposes lessons." | src/planner.ts:66 | live demo batch 1
- "It goes through three rounds, using the template writer for each new batch, and approves the waiting lessons on this tab." | src/app.ts:78 | live demo, batches 2 to 4
- "The server holds that visitor's work in memory, and a restart clears it." | src/app.ts:6 | read
- "`npm run eval` compares five template batches per channel with and without approval." | src/eval.ts:17 | ran npm run eval: three rows printed

## Not run

- `docker build`: not in the README and not run.
- Run without `LLM_GATEWAY_URL` was checked with npm start and the fast write call, not by clicking.

## Pictures

pending

## Unsure

none
