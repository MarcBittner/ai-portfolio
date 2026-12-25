# Claims

- "A route depends on what the system can take." | src/layered_defense/core.py:14 | live page: routes differ by system
- "An open gap with no route says so." | src/layered_defense/core.py:14 | live page: NZ collections batch needs a wrapper
- "Scope follows where card numbers go." | src/layered_defense/core.py:66 | live page: legacy receivables stayed in scope after tokenizing
- "only systems with payment or financial data are ever marked connected-to" | src/layered_defense/core.py:66 | read pci_scope()
- "Coverage and scope are recomputed from your rollouts." | src/layered_defense/api.py:45 | read api and page script
- "Twelve systems are scored on six layers, and layer coverage starts at 38%." | src/layered_defense/data.py:7 | live page
- "Eight systems are ready and one needs a wrapper. Coverage rises to 44%." | src/layered_defense/core.py:99 | live page
- "Lists up to eight of the highest scored gaps" | src/layered_defense/static/index.html:36 | read slice(0,8)
- "plus 15% for each extra country" | src/layered_defense/core.py:39 | read region_factor

## Not run

- `./run.sh setup` cannot make a pip environment on this machine; the same environment was made with `uv`, and `./run.sh test` was run in it.

## Pictures

Pending.

## Unsure

None.
