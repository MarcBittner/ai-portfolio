# Claims checked for README.md

- "A failing gate skips the promotion." | src/platformops/pipeline.py:84 | browser bad-release on ingest-api and field-app: promote skipped, rollback added
- "A resource with an unknown name is kept." | src/platformops/iac.py:80 | apply() on security-slip kept tmp-export-q3; browser: 1 item left for a person
- "The limit: only listed settings are compared, so a new setting added by hand to a known resource is not reported." | src/platformops/iac.py:62 | added ingress=all to a live resource: drift() returned nothing
- "A fix that does not work pages a person." | src/platformops/ops.py:80 | browser: agent-quota paged a person, etl-stalled healed; pytest
- "One-person services are listed." | src/platformops/ops.py:100 | browser table: field-app has no runbook and one deployer
- "The fix does not work, the first on-call does not answer, and the second takes it 13 minutes after detection." | src/platformops/ops.py:87 | browser: took it 13 minutes after detection

## Not run

- The live address: this session's network refuses hosts of that kind, so the steps were run on a local server.

## Pictures

pending

## Unsure

none
