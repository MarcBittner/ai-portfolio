# Claims

- "The fsn-prod cluster cannot lose a node, so its rolling upgrade is blocked." | src/pcephops/data.py:285 | local app: 89.9% used, blocked
- "The upgrade verdict comes from capacity after a node is lost." | src/pcephops/data.py:309 | local app
- "A cluster passes if its used space stays within 85% of the remaining nodes." | src/pcephops/data.py:279 | local app: rbx 75.5% passes, fsn 89.9% blocked
- "The limit: it is a total over the cluster and ignores how data sits on single disks." | src/pcephops/data.py:277 | read of ceph_cluster
- "A saving on paper is kept apart from a saving on the bill." | src/pcephops/data.py:448 | local app: $856 paper, $560 on the bill
- "Flat-billed servers show freed cores and memory." | src/pcephops/data.py:460 | local app
- "A change counts as verified when the recorded fall is at least 90% of the expected saving." | src/pcephops/data.py:492 | local app: three verified, two not
- "A workload above 80% CPU or 85% memory at its 95th percentile gets no saving." | src/pcephops/data.py:426 | read of workloads
- "Each provider, its size, software and monthly cost" | src/pcephops/data.py:103 | local app: five rows

- "Targets: size for 60% CPU at the 95th percentile, and 60% memory for databases or 75% for others." | src/pcephops/data.py:421 | read of workloads

## Not run

- no hosted demo: the steps ran on the local app

## Pictures

- pending

## Unsure

- none
