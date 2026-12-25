# Claims

Line numbers are in this project. "Local" means `./run.sh serve` from a copy of the project on port 8108, with no gateway set, probed with a script. "Live" means Chromium on the live address.

- "With CareWorks picked, four of seven records are rejected with a reason, and one US-style birth date is converted." | src/integration_sandbox/api.py:85 | local GET /api/map/careworks: ana, cho, eli, fay rejected; dee converted
- "All 24 delivery attempts get HTTP 401." | src/integration_sandbox/sandbox.py:96 | live step 3, RideCo, stale_secret: 24 rows, all 401
- "Press **Events never delivered successfully** to list six events." | src/integration_sandbox/static/index.html:74 | live step 4: the button listed six events
- "In the log box, change each 401 to 200 and press **Diagnose pasted log**." | src/integration_sandbox/diagnose.py:64 | live: verdict healthy, "every event was delivered on the first attempt"
- "**Rules decide the diagnosis.** Code picks the fault codes, the verdict and the escalation from the delivery rows." | src/integration_sandbox/diagnose.py:53 | local: all three customers with all four behaviours; live: edited rows changed the verdict
- "The limit: it knows six codes, and an edited log gets a verdict on the edited rows." | src/integration_sandbox/diagnose.py:12 | counted the entries of FIXES; live edit of the pasted log
- "**A model's diagnosis has two checks.** It is kept only if each id written as `evt_` plus digits is among the evidence listed, and it contains a keyword for the main fault." | src/integration_sandbox/diagnose.py:117 | ./run.sh test: stubbed replies with evt_999 or without a keyword were rejected
- "The rest of the text is not checked." | src/integration_sandbox/diagnose.py:117 | read the branch: no other comparison
- "**The follow-up note has its own checks.** A model note is kept only if each number written in ordinary digits is also in the rules note, and its text contains the flow word." | src/integration_sandbox/plan.py:87 | ./run.sh test: a stubbed reply with "99" was rejected; the flow condition was read in the code
- "Events are signed with HMAC-SHA256 and verified against the receiver's secret." | src/integration_sandbox/sandbox.py:96 | local and live stale_secret run: every signature rejected; healthy run: clean
- "**Same customer and behaviour, same delivery log.** Time is a simulated clock, so there is nothing to wait for." | src/integration_sandbox/sandbox.py:86 | local: each customer and behaviour run twice, logs equal
- "**Delivery:** each event gets up to four attempts, at 0 seconds, 60 seconds, 6 minutes and 36 minutes of simulated time." | src/integration_sandbox/sandbox.py:23 | RETRY_AT is 0, 60, 360, 2160 seconds; live stale_secret table shows four attempts per event
- "It reads the database of that run and returns up to 50 rows." | src/integration_sandbox/sandbox.py:158 | read fetchmany(50); local queries, including DELETE, a second statement and PRAGMA (refused)
- "The last 40 runs stay in memory, shared by all visitors, and run ids count up, so one visitor can read another's run." | src/integration_sandbox/sandbox.py:182 | local: after 40 more runs the first run id answered 404; no owner check in api.py
- "**Tests and eval:** the eval compares 12 delivery logs and 7 worker records with hand-written labels." | src/integration_sandbox/evaluate.py:24 | ./run.sh eval: 12 of 12 and 7 of 7

## Not run

- A model answer with a gateway on a local copy: no gateway set here. On the live address a small model worded one diagnosis.
- A model-worded follow-up note: none seen; its check was run only through the tests.
- `docker build`: not run (the README gives no Docker command).

## Pictures

Pending: a script adds docs/main.webp and docs/after.webp later.

## Unsure

- None.
