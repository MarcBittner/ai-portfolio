# Claims, for the reviewer

- "**Code sets the severity.**" | src/vigil/incident.py:135 | read _parse() and classify()
- "**A missing repository scan is labelled in an app's detail.**" | src/vigil/security.py:248 | read scan_repo()
- "**A standing breach alerts once.**" | src/vigil/alerts.py:228 | test_down_rule_fires_once_then_dedups passed
- "Findings with control mappings, a score and a spreadsheet export" | src/vigil/security.py:61 | read FRAMEWORKS and the CSV route
- "Degraded means the latest probe passed but recent availability is under 95%." | src/vigil/metrics.py:20 | read summarize()
- "sev1 when three or more apps or 30% are down, sev2 for any other outage, sev3 for degradation only." | src/vigil/incident.py:45 | read classify()

## Not run
- Try it steps 2 to 4 were run on a local copy, not on the live page, to create no account there. Step 1 was run live.
- The full test suite was not run to the end here: it is slow with this checkout's long target list.
- The Docker image was not built.

## Pictures
- pending

## Unsure
- none
