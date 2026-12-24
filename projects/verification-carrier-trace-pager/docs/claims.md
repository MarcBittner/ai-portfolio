# Claims checked for README.md

- "One headline decision for the whole API, and a 1 hour burn rate for each of three carriers" | src/carriertrace/api.py:42 | Seen on localhost: one headline and three tiles
- "Six choices; the one that fits the paging decision and the traces is allowed" | src/carriertrace/attribute.py:9 | Counted the buttons on localhost
- "Scores five labelled scenarios and four bad model answers" | src/carriertrace/evaluate.py:10 | Pressed Run the eval: 5/5 rows, 4/4 bad answers rejected
- "Code picks the fix." | src/carriertrace/attribute.py:71 | Read the act route: no model input
- "Failover is refused when bad requests start in our scoring service or on the outbound network." | src/carriertrace/attribute.py:62 | Pressed the failover button in both scenarios: refused
- "Unless the decision is quiet, a share below 60% allows only a hand over to a person." | src/carriertrace/attribute.py:56 | Read the code; no built-in scenario goes below 60%
- "A long and a short window must both burn too fast." | src/carriertrace/slo.py:8 | Three-minute blip on localhost: stay quiet
- "In the slow leak, the Carrier North tile reads "page" while the headline says to open a ticket." | src/carriertrace/api.py:24 | Opened the scenario on localhost: tile page, headline ticket
- "**Objective:** 99.9% of checks succeed." | src/carriertrace/slo.py:7 | Read OBJECTIVE
- "A carrier is named when it holds at least 80% of that hop's bad traces." | src/carriertrace/attribute.py:44 | Read the code
- "A JSON reply with no choices that is not marked offline fails the request." | src/carriertrace/llm.py:52 | Fake gateway sent an empty body object: HTTP 500; second reader saw null content give 500

## Not run

- Try it on the live address: this session's network refuses it. The steps were run on localhost with no model gateway.
- `Ask the model` with a real model: checked with a fake gateway and the tests only.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

None.
