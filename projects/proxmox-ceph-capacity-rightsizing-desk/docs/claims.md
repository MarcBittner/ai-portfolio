# Claims

- "Fill level is judged with a node gone." | src/cephdesk/data.py:92 | live page: fsn-prod 74.9% today, 89.9% after loss, Blocked
- "A cluster passes only if the data still fits within about 85% of the raw space left after losing one node." | src/cephdesk/data.py:86 | GET /api/ceph and the tests
- "Busy workloads show no saving." | src/cephdesk/data.py:140 | test_never_recommends_growing_or_shrinking_a_hot_workload passed
- "A flat-fee server saves nothing until it is cancelled." | src/cephdesk/data.py:173 | built a plan on the live page: Hetzner on the bill $0
- "Past savings are judged from invoice amounts." | src/cephdesk/data.py:196 | read verdict(); GET /api/bills
- "The plan saves 856 dollars a month on paper, and 560 reaches the next invoice." | src/cephdesk/data.py:190 | built that plan on the live page
- "The `fsn-prod` cluster is 74.9% full today but would reach 89.9% if one node died, so its upgrade reads "Blocked"." | src/cephdesk/data.py:105 | live page
- "Adding one to each of three existing nodes still leaves it over the line, because each of those nodes becomes a bigger loss." | src/cephdesk/data.py:119 | computed: 48+3 disks, losing a 9-disk node leaves a limit of 137.09 TB against 138 used
- "Nothing is connected: no Proxmox, Ceph or cloud account is read, and no model is used." | src/cephdesk/api.py:9 | read the imports: only the local data module

- "Memory is sized for 60% use on databases and 75% on others, and is never raised." | src/cephdesk/data.py:135 | read workloads(); targets are 0.60 and 0.75
- "A change counts as verified when the recorded drop is at least 90% of the expected amount." | src/cephdesk/data.py:200 | live page shows 276 of 280 as verified; verdict() uses 0.9

- "**Sizing:** processor count aims to put the 95th percentile near 60%, in steps of two, usually at least 2 and never above today's size, so a quiet machine can land well below." | src/cephdesk/data.py:136 | read workloads(); CPU target 0.60, capped at current size

## Not run

- Nothing skipped. Try it steps were run on the live address.

## Pictures

- Pending, added later by script.

## Unsure

- None.
