# Claims and how each was checked

- "Press **1. Inject a key rotation**. The page shows 33.24% of requests failing and 76.9% of the monthly error budget spent." | src/failmode/sim.py:38 | live page in Chromium and simulate() locally: 33.24% and 76.9%
- "Code names the cause, not the model." | src/failmode/agent.py:113 | investigate() for seeds 0 to 99 of each incident with no gateway: each failure named correctly, false alarm no_action
- "A cause is named only when exactly one of five hypotheses passes all three of its checks." | src/failmode/agent.py:113 | read the code; live rate-limit diagnosis showed 3/3 for one and fewer for the other four
- "The server refuses it unless an approval exists for that session and change." | src/failmode/api.py:147 | TestClient: execute 409, approve 200, execute from another session 409, execute 200, execute again 409
- "Limit: there is no sign-in, so any caller can approve." | src/failmode/api.py:147 | approve called with no credentials returned 200
- "Agent access is deny by default." | src/failmode/policy.py:24 | check() with unknown agent, unknown action and a tenant off the list: deny P1, P2, P4; the second reader found support-agent allows a made-up tenant, now stated
- "**Model of the platform:** 11 components, seven request types with traffic weights, and six tenants." | src/failmode/topology.py:30 | counted NODES, FLOWS and TENANTS
- "**Eval:** the eval command runs twelve variants of each incident type, checks evidence links, mitigations and sample access decisions, and passes only if each type is at least 0.95 accurate and the other checks hold." | src/failmode/evaluate.py:12 | ./run.sh eval on a copy and the Eval panel on the live page: pass, 12/12 each

- "The model only rewrites a note." | src/failmode/explain.py:48 | live page note, and a stub reply through summarize(): figures come from simulate(), meaning is not checked

## Not run

- "live page" results in this file come from the earlier session of this batch. In the later session the network refused the live address; a second reader checked the Try it steps on a local server, clicked through in a headless browser.
- All Try it steps were run on the live address. `./run.sh serve` was not started on its own. setup, test (43 passed), eval and demo were run on a copy.

## Pictures

- Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

- Nothing kept that could not be tried or read in the code.
