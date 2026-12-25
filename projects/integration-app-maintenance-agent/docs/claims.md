# Claims

- "A proposal is settings, not code." | src/appcare/api.py:23 | read runtime.py: a manifest is only looked up and compared; POST /api/tickets/APP-101/check with an extra key "run" gives 422 (tests/test_api.py)
- "Each app is a manifest of settings, such as permissions, field paths and a filter." | src/appcare/catalog.py:53 | read the Manifest model
- "One gate judges the agent, the model and you." | src/appcare/gate.py:34 | agent.py repair and model_proposal and api.py check and approve all call gate.run
- "All three are judged by the same check function." | src/appcare/api.py:59 | posted typed manifests to /check and /approve; verdicts came from gate.run
- "It passes a patch that drops a student's second course." | src/appcare/evaluate.py:38 | step 6 on the live address: "dedupe on email, loses second courses" shows as a miss
- "Hidden cases are held back while the agent repairs." | src/appcare/agent.py:75 | wrapped gate.run and called the repair route: include_hidden was False during the loop and True once at the end
- "The server re-runs the gate before a merge." | src/appcare/api.py:73 | TestClient: blocked and partner-review manifests gave 409, a repaired APP-101 gave 200
- "Turning signature checks off blocks the change." | src/appcare/gate.py:35 | verify_signature false on APP-104 gave BLOCKED with two failed checks, live and in TestClient
- "Of 11 bad patches the gate lets 1 through, and "tests are green" lets 9 through." | src/appcare/evaluate.py:52 | step 6 on the live address
- "Scores 16 hand-labelled patches against the checks" | src/appcare/evaluate.py:43 | counted the LABELLED list; step 6 shows 4 + 1 + 11
- "You see what the agent changed, a pull request with a diff, and seven checks that pass." | src/appcare/agent.py:95 | step 1 on the live address: 7/7 gates pass
- "The suggested fix is Blocked: two checks fail." | src/appcare/gate.py:34 | step 2 on the live address

## Not run

- none of the Try it steps; all were run on the live address with a headless browser.

## Pictures

- pending

## Unsure

- none
