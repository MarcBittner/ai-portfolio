# Claims

- "Apply runs the check again and applies nothing if a checked step is refused." | src/awsd/api.py:66 | pytest; live apply
- "Only the first 10 steps are checked, though the audit entry keeps up to 12." | src/awsd/engine.py:59 | read MAX_STEPS and Plan max_length
- "An empty name is refused." | src/awsd/api.py:68 | read; pytest
- "A reply whose plan fails gets one more try." | src/awsd/planner.py:29 | live: two attempts shown
- "After that, or if the gateway is not set or returns an error status, the plan comes from a search for the shortest path through the rules. A malformed gateway reply can make the request fail." | src/awsd/engine.py:74 | live label "verified search"
- "It looks only at a flag saying checks have not run." | src/awsd/domain.py:31 | engine.check: run-agent-evals then force-merge-now is safe
- "The agent evals step clears it, and then the merge is allowed with no owner or tests, although the refusal message says otherwise." | src/awsd/domain.py:31 | engine.check run
- "Four invented situations: a change to ship, a looping agent, a new internal tool and data access" | src/awsd/domain.py:61 | live page
- "Two of the four situations carry a note." | src/awsd/domain.py:61 | read
- "The audit list holds the last 200 entries, is shared by all visitors and is lost on restart." | src/awsd/api.py:79 | read

## Not run

- none

## Pictures

pending

## Unsure

- none
