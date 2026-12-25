# Claims

- "Press **Replay webhooks**. Two deals post, one after two retries." | src/commsync/engine.py:81 | pressed on the live demo: evt-01 and evt-02 posted, evt-02 after two 503 waits
- "Sends six wrong calls to the checks, and scores the model on five failures" | src/commsync/evals.py:23 | live demo: "6 of 6 wrong calls blocked" and "Model answered 5 of 5"
- "Delivers eight signed sample events, with a repeat and two simulated outages" | src/commsync/samples.py:16 | eight entries in EVENTS; evt-02 has flaky 2
- "Replays five deals through a new revision and lists differences in cents" | src/commsync/canary.py:5 | canary.run("rev-float") returned 8 differences over 5 deals
- "The model picks a tool and code computes the money." | src/commsync/agent.py:81 | parse_call accepts the four tools with string arguments; journal() computes amounts
- "A change has to pass checks before approval." | src/commsync/engine.py:105 | test_blocked_call_cannot_be_approved passed
- "A field rename, agent swap or new posting date each has its own checks, then a trial journal once those pass, and the server answers 409 to approval of a blocked call." | src/commsync/api.py:101 | read the handler; test_blocked_call_cannot_be_approved passed
- "Holding for a person passes without checks, and the check for orders in free text matches a few phrases alone." | src/commsync/agent.py:36 | read gate() and the INSTRUCTION pattern
- "A rule table covers for the model." | src/commsync/agent.py:149 | live demo evt-07: reply rejected for wrong arguments, rule table answered
- "Some malformed replies, such as a tool given as a list, make the request fail instead." | src/commsync/agent.py:81 | parse_call with "tool":["x"] raised TypeError
- "Editing what a logged entry says shows." | src/commsync/engine.py:36 | live demo: chain broken at entry 1
- "Removing the newest entries, or rewriting the hashes too, goes unnoticed." | src/commsync/engine.py:36 | popped the last entry: verify() returned None

## Not run

- Try it steps were run on the live demo; on step 3 the live model's reply was rejected and the rule table proposed a hold.
- The Run it commands were run on a copy of the folder, except the final `uvicorn` line, which was not started for this project.

## Pictures

pending

## Unsure

