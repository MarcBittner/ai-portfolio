# Claims

App: `uvicorn desk.api:app` on a local port, driven in Chromium. Extra cases with short Python scripts against the same code.

- "No design comes out of missing basics." | src/desk/design.py:25, tests/test_desk.py:19 | pressed the analytics sample: no design, the message names the three missing answers
- "Limit: missing growth counts as zero and a missing site count as one, so those two can make a design look cheaper." | src/desk/design.py:17, src/desk/design.py:31 | design with growth left out gave 500, 500 and 500 TB
- "The recommendation is the cheapest option without a known limit." | src/desk/design.py:58, src/desk/design.py:59, tests/test_desk.py:50 | ran the samples and a sweep of inputs: hybrid or cloud-native was picked, on-premises was not
- "In the backup sample the cloud-only design is cheaper, but it leaves several sites without one namespace, so hybrid is chosen." | src/desk/design.py:42 | ran the sample: cloud-only 1488950, hybrid 2663781, two sites
- "A failed check blocks sign-off, even when it is accepted." | src/desk/signoff.py:15, tests/test_desk.py:38 | Link Gbps 0.1, both boxes ticked, Request sign-off: not signed off, failed: Replication meets RPO
- "Read speed stays marked as open." | src/desk/poc.py:93 | open in the three samples that reach the checks; ticking its box was enough to sign off
- "Under 3. Design and 3-year cost the hybrid design is recommended at $1,424,917." | src/desk/design.py:49 | read on the page
- "The test table shows that restoring 300 TB over the network takes 190.5 hours, against a target of 48." | src/desk/design.py:21, src/desk/poc.py:86 | read on the page after pressing the backup sample
- "Discovery is 29% complete, ten questions are listed, and no design is offered." | src/desk/qualify.py:37 | read on the page after pressing the analytics sample: 4 of 14 answers present

## Not run

- The Try it steps on the live address: the network here refuses it. They were done on a local copy.
- The container image: not built. Local Python was 3.13, the container uses 3.11.

## Pictures

- `docs/main.webp` and `docs/after.webp`: taken from the live page on 2026-12-24.

## Unsure

Nothing left in the README.
