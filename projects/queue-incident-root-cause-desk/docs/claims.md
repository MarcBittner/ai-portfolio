# Claims

For the reviewer: each line is a sentence of the README, where the code backs it, and what was run.

- "**The cause comes from the signals.** The app simulates the hour minute by minute and names the earliest problem it sees." | src/rootcause/analysis.py:13 | live demo: each incident named a different cause; typing 360 changed the replay verdict
- "Limit: low concurrency is named only when no other problem appears." | src/rootcause/analysis.py:50 | read in code
- "**A fix must survive the same traffic.** It passes if the oldest message is at most five minutes old at each simulated minute end, with zero duplicates and dead letters after rounding." | src/rootcause/sim.py:104 | live demo: incident settings still fail, proposed fix survives; pytest 13 passed
- "**Monitors are tried against the incident.** Each shows the first simulated minute it would page, or says it does not fire." | src/rootcause/analysis.py:94 | live demo monitor table
- "**Settings are Terraform variables.** A test fails if a setting has no variable in `infra/`, or a monitor name or metric is missing there." | tests/test_incidents.py:73 | pytest 13 passed; test read
- "2. Press **Use proposed fix**. The Terraform change sets the visibility timeout to 408 seconds and the function timeout to 68, and duplicates drop to 0." | src/rootcause/analysis.py:64 | live demo: -30 +408, -60 +68, duplicates 0
- "The batch time monitor would page at minute 15, 26 minutes before the first customer ticket." | src/rootcause/analysis.py:94 | live demo: minute 15, 26 min before the ticket
- "Now the cause is DynamoDB write capacity, with 115,588 messages dead-lettered." | src/rootcause/sim.py:42 | live demo: 115,588 dead-lettered, 0 after the proposed fix
- "The visibility timeout is at least six times the function timeout." | src/rootcause/analysis.py:80 | read in code; live demo 408 = 6 x 68

## Not run

terraform was not run.

## Pictures

Pending: added later by a script.

## Unsure

None.
