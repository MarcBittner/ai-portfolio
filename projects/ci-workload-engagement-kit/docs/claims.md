# Claims

- "You get the gaps, some with sample runs, the exit criteria, and monthly compute falling from $3,917 to $726 in the replay." | src/ciengage/engine.py:421 | live app, button 1: "Monthly compute $3,917 to $726"
- "It comes back as a change request of 24 extra hours." | src/ciengage/engine.py:17 | live app and engine.classify_text: change_request, 24
- "Code decides the figures and the verdict." | src/ciengage/api.py:80 | read explain(): the plan is computed before the model is called
- "It computes the gaps, estimate, readiness and verdict." | src/ciengage/engine.py:324 | ran engine.full for all three customers with no gateway
- "With a gateway, the model is sent a short summary and asked for at most three sentences, and its text can still argue otherwise." | src/ciengage/llm.py:39 | read system_for and prompt_for
- "The estimate rests on assumed constants, not measurements." | src/ciengage/engine.py:13 | read SHARD_OVERHEAD, COLD_START, IDLE_TAIL
- "A reply with an unknown run of plain digits is replaced." | src/ciengage/llm.py:71 | the live app rejected one reply and showed the template
- "Each run must appear in the facts, so a new number built from known runs passes." | src/ciengage/llm.py:71 | read grounded()
- "A number written in words passes, and so does a wrong sentence built from the right numbers." | src/ciengage/llm.py:67 | grounded("decline after twelve hours", "a 1") and grounded("cost 29 and 4", "a 4 b 29") both returned True
- "Files are ready only when every agreed criterion passes." | src/ciengage/engine.py:346 | live app button 2: not ready until the fix was applied
- "The validator reads the generated YAML back and checks queues, tools, secrets, artifacts, timeouts and quotas." | src/ciengage/engine.py:196 | read validate()
- "A replay whose p95 build time drifts from history blocks the files." | src/ciengage/engine.py:262 | the eval scenario "history exported before the pool was resized" is blocked
- "The replayed p95 build time must be within 5% of the recorded one, though accepting a history refresh replaces the record with the replay." | src/ciengage/engine.py:262 | read the history check
- "The sample histories were made by the same replay model, so they match by construction." | src/ciengage/data.py:1 | read _base()
- "New asks are sorted by rules." | src/ciengage/engine.py:407 | read kind_of and classify
- "Wording misleads them: a request to speed up \"the training job queue\" is routed out as training." | src/ciengage/engine.py:397 | classify_text("Please speed up the training job queue") returned route_out
- "Evaluation: 14 scenarios, ten of them with faults injected by hand." | src/ciengage/evaluate.py:1 | evaluate.run(): scenarios 14, gate pass
- "A cold start can let a later step begin first." | src/ciengage/engine.py:65 | a second reader replayed the sample data: some later steps started first, only after a cold start

## Not run

- The run commands were run in a copy of the folder on Python 3.13, not on 3.11.
- The Dockerfile was not built.

## Pictures

Pending: docs/main.webp and docs/after.webp are linked and will be added by a script.

## Unsure

Nothing.
