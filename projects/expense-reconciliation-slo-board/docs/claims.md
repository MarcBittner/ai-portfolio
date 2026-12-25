# Claims

- "Rules pick the cause, not the model." | src/reconboard/api.py:100 | live demo: model said "transient" for the month-end spike, verdict stayed capacity
- "The suggested action and the gate use the rules' cause, and a model that disagrees is marked as disagreeing." | src/reconboard/api.py:100 | live demo, same incident
- "A model reading must name a listed cause." | src/reconboard/investigate.py:44 | pytest test_bad_model_replies_are_rejected; live demo showed a reply with no JSON as rejected
- "The limit: a cited id that exists passes whether or not it supports the cause, and some malformed replies crash the request." | src/reconboard/investigate.py:52 | a cause sent as a list returned 500; "E1, E99" is cut to E1
- "Summary numbers are compared with the facts." | src/reconboard/record.py:79 | pytest test_model_summary_with_invented_number_is_discarded
- "The limit: commas are dropped first, so a wrong figure can pass, as can "Nothing was lost."" | src/reconboard/record.py:66 | read unsupported_numbers(); stubbed summaries with 1,4 and without digits were accepted
- "A fix is checked before it runs." | src/reconboard/api.py:100 | live demo: rollback blocked, restart allowed, replay blocked
- "Restart, rollback, failover and scale-out each need their matching cause, and replay is blocked if a failed request lacks an idempotency key." | src/reconboard/gate.py:25 | live demo; read check()
- "The limit: the approver name is not verified, and two spaces are accepted." | src/reconboard/api.py:36 | TestClient decide with approver "  ": allowed true
- "A blip gets no action." | src/reconboard/gate.py:22 | live demo: two-minute spike, paging the owner blocked
- "If no page was firing when the incident opened, the verdict is transient and each action is blocked, including paging the owner." | src/reconboard/gate.py:22 | same
- "The limit: the gate does not read the alerts again after a fix." | src/reconboard/api.py:95 | read decide(): the stored verdict is used
- "Press Restart the matcher and let Pub/Sub redeliver: all 240 sampled transactions match and the alert drops from page to ticket." | src/reconboard/gate.py:62 | live demo: "240 of 240 matched", alert ticket
- "Press Run the investigation. The rules say "matcher stalled", two evidence lines light up and the next commands appear." | src/reconboard/investigate.py:31 | live demo: E1 and E6 lit
- "Six seeded incidents, from a stalled worker to a two-minute spike" | src/reconboard/sim.py:64 | read SPECS
- "Objective, burn rates, budget left and alert state for four services" | src/reconboard/slo.py:25 | live demo board has four rows
- "Re-runs the rules and gate over 48 variants" | src/reconboard/evaluate.py:19 | live demo and python -m reconboard.evaluate: PASS
- "Tests: the gate runs six incidents with eight seeds each, not real ones." | src/reconboard/evaluate.py:11 | python -m reconboard.evaluate
- "Budget left: the part of the 30-day window with no data is assumed to have burned at 20% of budget." | src/reconboard/slo.py:66 | read evaluate()
- "Privacy: there is no login." | src/reconboard/api.py:15 | read the routes

## Not run

- The live-demo steps listed below were done by the earlier session of this batch. The session that finished the batch could not reach the live address (its network refuses the host).

- All five Try it steps were done on the live demo.
- Terraform and Helm files were read, not validated or applied.
- The Dockerfile was not built.
- No model gateway was run locally; model replies were stubbed.

## Pictures

Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure

None.
