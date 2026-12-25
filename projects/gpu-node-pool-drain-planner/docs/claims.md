# Claims

- "Each planned wave is checked against every service's budget." | src/drainplan/drain.py:62 | GET /api/waves for fixes, h100 and onprem: every wave had safe true; read plan_waves
- "A wave holds at most three nodes." | src/drainplan/drain.py:9 | the onprem scope gave waves of 3, 3, 3 and 1
- "The limit: the overnight batch service has a minimum of 0, so losing it is not reported." | src/drainplan/drain.py:14 | GET /api/pdb shows batch-captions min_available 0
- "The page shows first what one big drain would break." | src/drainplan/static/index.html:86 | pressed H100 pool and All on-prem racks: the page named chat-70b and coder-32b
- "One approval of a node fix covers at most 25% of the fleet's GPUs." | src/drainplan/state.py:48 | POST approve F-ROLL gave 409; canary gave 32 of 136 GPUs
- "The limit is per approval: several canary batches in a row can roll the whole fleet, and there is no sign-in." | src/drainplan/state.py:39 | POST canary approve and apply of F-ROLL repeated until no node was left
- "The server refuses to apply a fix that has not been approved." | src/drainplan/state.py:59 | pytest test_apply_refused_before_approval_and_fixes_node_after passed
- "Rolling drain opens first, on Nodes with open findings: 5 nodes that are safe to drain together, shown as two waves." | src/drainplan/api.py:80 | loaded the page
- "Press H100 pool. Draining all three at once is unsafe: chat-70b would go from 3 replicas to 0, and it needs 3." | src/drainplan/drain.py:49 | pressed the button
- "Two waves follow." | src/drainplan/drain.py:55 | pressed H100 pool
- "The plan has four waves." | src/drainplan/drain.py:55 | pressed All on-prem racks
- "Budgets: drain.py sets the minimum to 75% of a service's replicas, rounded up, and to 0 for the batch service." | src/drainplan/drain.py:16 | GET /api/pdb
- "Data: 22 nodes with 136 GPUs and eight services, written in fleet.py." | src/drainplan/fleet.py:80 | read the file, GET /api/fleet

## Not run

Nothing in Try it was run on the live address: this session's network refuses that host. Steps 1 to 3 were run in a browser on the app started locally. Step 4 was run the same way.

## Pictures

Pending.

## Unsure

Nothing.
