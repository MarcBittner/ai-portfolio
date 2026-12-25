# Claims checked

- "Code mappings carry dates." | src/coverage_lineage/feeds.py:33 | live page: pressed 2026-06-01; C-5500's second row changed to BUSINESS_PERSONAL_PROPERTY v2
- "A row with an error is kept out of the published table." | src/coverage_lineage/pipeline.py:90 | live page showed 7 published and 3 rejected; a local run with limit "1m" raised ValueError and built nothing
- "The published shape has a version." | src/coverage_lineage/contract.py:30 | pressed the three buttons; a local diff with two fields made optional returned "identical"
- "Source fields keep their history." | src/coverage_lineage/pipeline.py:100 | clicked row 1 on the live page: raw field, raw value and transform listed per field
- "Open the page. The top card shows 10 records in, 7 published and 3 rejected, with a count for each rule that failed." | src/coverage_lineage/pipeline.py:133 | live page top card
- "The top card shows 10 records in, 7 published and 3 rejected, with a count for each rule that failed." | src/coverage_lineage/pipeline.py:133 | live page top card

- "A limit written as nan or inf passes the limit rule." | src/coverage_lineage/pipeline.py:82 | second reader set the limit to nan and inf: no limit_positive issue

## Not run

- Docker build.

## Pictures

- pending: added later by a script.

## Unsure

- none
