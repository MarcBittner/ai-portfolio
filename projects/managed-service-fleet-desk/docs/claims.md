# Claims checked against the code

- "Applying them raises replicas, turns on backups and TLS, makes the service private, picks a supported version or moves it to another cluster." | src/msfd/standards.py:66 | live page: apply on orders-db, audit with all boxes
- "The limit: each move is chosen on its own, so two moved services are not checked together for room." | src/msfd/standards.py:109 | code read: apply_fixes per request against fixed used figures
- "The single check, the fix and the audit read the same list." | src/msfd/standards.py:92 | code read
- "The limit: the upgrade plan has its own rules, and applies the standards only when its box is ticked." | src/msfd/api.py:62 | live page with and without the box
- "It blocks a skipped minor version on the same major version, a version above an operator's range, a single replica and too little spare CPU to drain one node." | src/msfd/upgrade.py:16 | live page: all four seen
- "There is no model in the app." | src/msfd/api.py:1 | code read of src/msfd
- "A request with an unknown component, plan or cluster, or with replicas outside 1 to 9, is refused." | src/msfd/api.py:44 | tests/test_core.py and code read
- "A target version that is not a number fails with a server error." | src/msfd/upgrade.py:12 | local POST with target "x" answered 500

## Numbers
- "Conformance reads 74.3%, with 2 of 5 clean." | src/msfd/standards.py:109 | live page
- "It reads 100%." | src/msfd/standards.py:109 | live page with seven boxes
- "You get a plan in three waves of 4 nodes." | src/msfd/upgrade.py:35 | live page
- "It is blocked: two operators do not support the next version and only 3 CPU are spare." | src/msfd/upgrade.py:31 | live page
- "**Price:** CPU at 0.031 an hour for 730 hours, memory at 3.2 per GB a month, storage at 0.09 per GB and backups at 0.03 per GB, per replica." | src/msfd/placement.py:6 | code read

## Not run
- `./run.sh setup` needs the venv module, which this machine lacks; the same venv and install were made with uv, then `.venv/bin/pytest -q` (11 passed, 1 failed) and `./run.sh serve` were run.

## Pictures
pending

## Unsure
none
