# Claims

- "The verdict is engineer review, and one rehearsed run sends 3,891 texts, 231 of them repeats and 1,950 at night." | src/automation_gate/sim.py:126 | api.gate on the listing script: 3891 messages, 231 duplicates, 1950 in quiet hours
- "A timed-out request is retried and one payee is paid $250 too much." | src/automation_gate/sim.py:123 | api.gate on the refund script: extra_cents 25000
- "Code gives the verdict." | src/automation_gate/api.py:39 | read gate(): the model is not called there
- "Rules and a rehearsal set it, and the model's reply does not feed into it." | src/automation_gate/api.py:39 | same
- "The rules are narrow: bulk-send guards are recognised by name, so a variable called `seen` counts as removing repeats even if it does nothing." | src/automation_gate/rules.py:19 | a script with seen, consent, throttle and local_hour set to 1 that texts every lead got SHIP
- "The rehearsal runs only known text." | src/automation_gate/api.py:44 | test_edited_code_is_analysed_not_run
- "A script runs only if its whole text matches a built-in script or stored fix, and the rules did not block it." | src/automation_gate/api.py:44 | read gate() and TRUSTED
- "A model explanation is filtered." | src/automation_gate/validate.py:21 | read explanation()
- "Some new numbers bring back rule text." | src/automation_gate/validate.py:35 | Eval tab cases and tests
- "It is pattern matching, so wrong sentences can pass: \"safe to use\" does, and so does \"3 million\"." | src/automation_gate/validate.py:12 | explanation() accepted "ten thousand people, 8 of them"
- "A model fix must score better." | src/automation_gate/validate.py:47 | read fix()
- "The model's code is reviewed by the same rules." | src/automation_gate/validate.py:47 | read fix(); tests
- "This does not check that the calls work or that the new code does the same job." | src/automation_gate/validate.py:47 | a fix that only emails one agent was accepted as a fix for the refund script
- "A script over 6,000 characters is refused." | src/automation_gate/api.py:19 | local server: 6,000 characters answered 200, 6,001 answered 422

## Not run

- The Try it steps on the live address: it answered 502 on 2026-12-25. They were run on a local server.
- The Dockerfile was not built.
- The run commands were run in a copy of the folder on Python 3.13, not on 3.11.

## Pictures

Pending: docs/main.webp and docs/after.webp are linked and will be added by a script.

## Unsure

Nothing.
