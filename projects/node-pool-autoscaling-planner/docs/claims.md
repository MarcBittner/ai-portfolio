# Claims

## Sentences

- "Pods wait 1265 pod-minutes a day for a node." | src/nodeplan/plan.py:81 | pressed through the live page; it showed 1265 → 0; `nodeplan` on evening-peak.yaml printed the same
- "With the plan they wait 0, and node cost falls from $131.22 to $107.73 a day." | src/nodeplan/plan.py:81 | live page showed $131.22 → $107.73; the command printed the same
- "Code computes, the model rewords." | src/nodeplan/plan.py:22 | read plan.py and sim.py, neither imports llm.py; analyze works with LLM_GATEWAY_URL unset
- "A reply with an unlisted group of digits is replaced." | src/nodeplan/llm.py:32 | stubbed reply "999 dollars" was replaced; "nine thousand dollars" was kept; "$0.131" was kept
- "It works with no model." | src/nodeplan/llm.py:53 | unset gateway and unreachable gateway gave the template; null content gave 500; a bad port gave 500
- "The fix is replayed, not just listed." | src/nodeplan/plan.py:81 | a scenario with 34000 requests per second and 60 minute boot still had 19415 waiting pod-minutes after the plan
- "No more than 8 warm spare nodes are tried." | src/nodeplan/plan.py:15 | same run, no spare-node finding for the general pool
- "Approval names a plan." | src/nodeplan/api.py:67 | blank name 409, wrong code 409, healthy plan 409, correct 200; old code accepted after editing one traffic value
- "A pool shrinks on the third quiet step in a row." | src/nodeplan/sim.py:129 | read: low must exceed SCALE_DOWN_AFTER = 2
- "It looks for five problems: a CPU request more than twice real use (p95), a `minAvailable` not below the minimum replica count, a critical workload on spot nodes, a peak above the pool maximum once those are changed, and waiting pods that up to 8 warm spare nodes would clear." | src/nodeplan/plan.py:30 | read the five finding codes in plan.py

## Not run

- `export LLM_GATEWAY_URL` with a real gateway: none here. Explain with model was run on the live page only.

## Pictures

pending

## Unsure

none
