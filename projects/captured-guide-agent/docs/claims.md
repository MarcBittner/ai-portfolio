# Claims checked

- "A run counts as done when the records hold the expected result and nothing else." | src/guideagent/agent.py:134 | "Let the assistant do it" showed "Checked against the app's own records"; replay showed "Failed"
- "It is refused if it is the wrong kind, is marked or worded as destructive, shares no word with the step or its listed synonyms, or names the wrong month." | src/guideagent/agent.py:25 | test_a_model_that_picks_the_destructive_control_is_refused passed for four guides
- "On the "New step" release the assistant stops at a dialog the guide never saw." | src/guideagent/agent.py:125 | page showed "Waiting for your approval", then "seats set to 12" after "Approve and finish"
- "The limit: they miss some negations, so "do not use sso" still picks the sign-on guide." | src/guideagent/guides.py:94 | understand("do not require single sign-on") returned the sign-on guide; a second reader ran "do not use sso"
- "The tuned one needs two queries." | src/guideagent/listing.py:50 | tab "Guide library API speed" showed 2 queries

## Not run

- Live demo: there is none (scripts/not-live-demos.txt). All steps were run on a local copy with Chromium.
- A real model gateway: none was available.

## Pictures

Pending, a script adds them.

## Unsure

None.
