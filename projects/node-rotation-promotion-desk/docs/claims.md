# Claims

- "Code decides the gate, the model writes the brief." | src/noderot/engine.py:279 | read the gate; pytest 13 passed; grepped engine.py for model calls, none
- "A model reply with a run of digits that the facts lack is replaced by a fixed template." | src/noderot/llm.py:31 | pytest test_model_reply_with_an_invented_number_is_rejected passed; the limit (digits only) read at llm.py:28
- "The change has a content id." | src/noderot/engine.py:266 | live app: the id changed from e3d17f2c89b9 to c5e07c443394 to aa195525c35f as fixes were added
- "The browser reports which id staging rotated, and the server does not record it." | src/noderot/engine.py:287 | local run: posted the id from /api/change to /api/promote without any rotate call, check 1 passed
- "Production gets its own preflight." | src/noderot/engine.py:290 | live step 4: blocked on pdb-blocks-drain and zone-pinned-volume after staging was clean
- "The author's name cannot approve." | src/noderot/engine.py:293 | local run: approver " RELEASE-BOT " was refused
- "The fixes go into the change and staging replaces its 3 nodes with no outage or errors." | src/noderot/engine.py:174 | live step 3 showed 3 of 3 nodes replaced, no outage, no errors
- "The page says it was not promoted: production has two problems that staging did not show." | src/noderot/engine.py:290 | live step 4
- "Paste a cluster of 2 to 12 nodes as YAML to see problems found and a simulated rotation" | src/noderot/engine.py:36 | live app: Check my YAML listed three problems and a stuck rotation; limit read
- "With a surge of one, a new node is added, the old one is cordoned, then pods are evicted one at a time." | src/noderot/engine.py:182 | live step log; read the loop
- "For a service with two or more replicas, a disruption budget that allows no eviction stops the run." | src/noderot/engine.py:192 | live Check my YAML: stuck on api
- "Five checks: same change rotated, staging clean, production clear, no drift, second person" | src/noderot/engine.py:286 | live app: five rows in the gate table
- "8 hand-labelled clusters compared with what the code finds" | src/noderot/evaluate.py:54 | live app Eval button: 8 of 8

## Not run
- `pip install -e '.[dev]'` was run as `uv pip install` into a fresh environment; the other commands ran as printed (port changed for the server).

## Pictures
pending

## Unsure
none
