# Claims

- "The findings come from fixed rules." | src/fleetdesk/fleet.py:11 | read fleet.py and org.py; ran the sample twice with the same lists
- "No model is called: fleet.py and org.py compare fields in the input with set conditions, so the same input gives the same list." | src/fleetdesk/org.py:6 | read both files; no network call in them
- "The limit: a fleet rule meant for production applies only when env is exactly \"prod\"." | src/fleetdesk/fleet.py:23 | a cluster with env production and no default_deny gave no finding
- "A network link is flagged when a side lists no routes." | src/fleetdesk/org.py:23 | sample org gave one missing-route finding
- "The limit: it does not check that the listed routes point anywhere useful, and a path through a third account does not count as a link." | src/fleetdesk/org.py:23 | a link with routes_b ["junk"] gave no finding; read the no-path rule
- "A unit marked stateful is left off the automatic apply list." | src/fleetdesk/iac.py:64 | prod VPC change: rds-metadata only under Apply by a human
- "The limit: a unit that depends on it and is not marked stays on the automatic list, and the app applies nothing itself." | src/fleetdesk/iac.py:64 | a dependent of a stateful unit was in apply_on_merge
- "You see 12 findings, all on the cluster eks-prod-us-east-1, with the high ones first." | src/fleetdesk/fleet.py:47 | browser: 1 · EKS fleet, Check
- "It runs at once and lists 8 findings, such as two network ranges that overlap." | src/fleetdesk/static/index.html:64 | browser: pressed 2 · AWS accounts

## Not run

- The live address is refused by this session's network. The Try it steps were run in a browser against a local `python -m fleetdesk`.
- The Docker image was not built.

## Pictures

Pending. Not taken by me.

## Unsure

Nothing kept that I could not check.
