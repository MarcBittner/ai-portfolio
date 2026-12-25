# Claims

- "Code decides what passes." | src/convoygate/gate.py:105 | pytest; eval 15/15 and 2/2; probe: a plan serving only Aid station Amber passed.
- "A passed plan is checked again before publishing." | src/convoygate/service.py:54 | live step 4 refused with ROUTE_CLOSED.
- "Risky plans need two names." | src/convoygate/gate.py:96 | live step 3; probe: "Sam" then "Sam." published.
- "A quick repeat publish is dropped." | src/convoygate/bus.py:72 | live Publish again showed duplicate dropped.
- "A rejected model draft gets one retry." | src/convoygate/planner.py:96 | test_model_output_is_gated_and_repaired; live model draft said second try.
- "Eval: 15 of 15 bad proposals are caught and 2 of 2 good ones pass." | src/convoygate/evaluate.py:42 | python -m convoygate.evaluate and live Run the eval.
- "Shows approved, rejected and out-of-date notices" | src/convoygate/static/index.html:73 | live event table.

## Not run

- The Docker command was not run; the live demo reports NATS JetStream. The `LLM_GATEWAY_URL` route was not run locally.

## Pictures

Pending; a script adds docs/main.webp and docs/after.webp.

## Unsure

None.
