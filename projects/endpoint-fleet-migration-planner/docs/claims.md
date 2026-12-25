# Claims

- "Rules set the diagnosis." | src/fleetmig/diagnose.py:41 | python -m fleetmig.evaluate; live device detail
- "Ordered rules read device fields and log text, and the first match wins." | src/fleetmig/diagnose.py:45 | read the if/elif chain; eval 257 of 257
- "The model's second opinion is only shown beside it." | src/fleetmig/llm.py:105 | pressed Explain with the model on the live page
- "A note with a run of digits that is not in the facts, or longer than 500 characters, is swapped for a template." | src/fleetmig/llm.py:38 | llm.grounded('999 broken','x 1') gave False; read the length test
- "A wrong statement with no new digits passes." | src/fleetmig/llm.py:34 | llm.grounded('nine hundred broken','x 1') gave True
- "A model query has to pass the linter." | src/fleetmig/llm.py:169 | live all-platforms draft: model query failed lint, template shown
- "It is then compared with a stock query, and a gap over 20 points in pass rate is flagged, with an empty dry run counted as zero." | src/fleetmig/api.py:122 | live macOS draft flagged CHECK THE LOGIC
- "The linter reads an unquoted name right after FROM or JOIN, so a second table in a comma list goes unchecked." | src/fleetmig/osq.py:34 | lint of 'select 1 from os_version, programs' on linux passed
- "The stock queries cover only encryption, agent version and operating system version." | src/fleetmig/llm.py:129 | template_sql('screen lock must be on') returned the OS version query
- "A dry run separates silence from failure." | src/fleetmig/osq.py:113 | live dry run table showed no data apart from fail
- "No data" means the diagnosis says the device is not reporting." | src/fleetmig/osq.py:126 | read the cause list in dry_run
- "Data: a seeded generator makes 245 records with eight injected causes." | src/fleetmig/data.py:45 | counted the plan list; live header says 245
- "It shows 240 devices that should exist, 209 enrolled, 174 healthy and 5 records for retired machines." | src/fleetmig/diagnose.py:76 | read the live Fleet health tiles
- "Below, the server differs from git in four places, with a recovery plan." | src/fleetmig/config.py:69 | live Config as code showed 4 drift rows
- "The merge is blocked: one proposed policy passes and two fail." | src/fleetmig/config.py:46 | live Config as code
- "Four waves with their gates, verdicts and any findings" | src/fleetmig/rollout.py:12 | live Rollout gates
- "Its only gate is that coverage, so faulty devices do not hold it." | src/fleetmig/rollout.py:73 | run_all(): wave 1 PROMOTE with four findings
- "Projections: "after fixes" assumes each finding in that wave is repaired, and devices not yet migrated count as healthy." | src/fleetmig/rollout.py:43 | read effective_cause and run_all
- "Eval: the fleet plus 12 hand-written edge cases, 16 labelled queries for the linter, and the rollout sequence." | src/fleetmig/evaluate.py:22 | python -m fleetmig.evaluate: 12/12 and 16/16
- "Privacy: the fleet is rebuilt at start and the code keeps no record of what you type." | src/fleetmig/data.py:97 | read api.py: no write of request data
- "API: `/api/dryrun` does not require a passing lint." | src/fleetmig/api.py:110 | posted a query on an unknown table: lint failed, dry run returned counts
- "A reply of an unexpected shape can cause a server error." | src/fleetmig/llm.py:82 | read the caught errors: IndexError is not among them

## Not run

- None of the Try it steps were skipped. They were done on the live page. The Run it commands were run in a copy of the folder; the server was checked with curl and then stopped.

## Pictures

- Pending. `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

- None.
