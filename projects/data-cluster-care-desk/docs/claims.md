# Claims

- "**Rules in code decide what is wrong.**" | src/clustercare/checks.py:297 | read checks.py and api.py: no model or outside call
- "No model is used, and the health thresholds can be read in one file." | src/clustercare/checks.py:6 | read the rules; the alert verdict limits live in slo.py and are not health findings
- "**Each finding has its own step.**" | src/clustercare/checks.py:13 | built plans for the three clients with findings
- "**The plan is rehearsed on a copy.**" | src/clustercare/plan.py:40 | edited disk_used_gb to 9000: one finding stayed open
- "**The playbook pauses before each step.**" | src/clustercare/plan.py:19 | read the YAML for two clients: a precheck pause for each step
- "It reads \"3 of 4 client platforms need work\" and opens **Larkspur Clinics**: a nearly full Redis that holds sessions and is allowed to evict them." | src/clustercare/static/index.html:83 | live page
- "says unread Kafka messages start to be deleted in about 260 hours." | src/clustercare/checks.py:259 | live page and tests/test_checks.py:53
- "the rehearsal reads 5 findings before and 0 after" | src/clustercare/plan.py:50 | live page
- "change the snapshot age from 97 to 2 and press **Re-run checks**." | src/clustercare/fleet.py:11 | live page: finding gone, reset brought it back
- "A box holding a list shows an unreadable \"[object Object]\" message, and one holding null checks the stored readings." | src/clustercare/api.py:30 | live page with [] and null
- "the app stores nothing a visitor sends" | src/clustercare/api.py:80 | read api.py: no writes

## Not run

- The Docker image was not built: no Docker daemon here.
- The playbooks were not run against any system.

## Pictures

- docs/main.webp and docs/after.webp: pending, made later by a script.

## Unsure

- None.
