# Claims checked

- "The **Matches Meta today** check fails with 428 leads missing, and cost per lead reads $33.41 in the warehouse against a true $20.23." | src/adpipe/pipeline.py:143 | live page on open
- "The ad set with the cheapest leads ranks 4 of 4 on cost per qualified lead." | src/adpipe/pipeline.py:133 | live page verdict line
- "Eight rows are set aside, and **Schema contract** and **Freshness** fail." | src/adpipe/pipeline.py:73 | live page with the renamed field
- "Past days are loaded again." | src/adpipe/pipeline.py:65 | live page, 7 day window: every day matches
- "Seven days is enough here because the sample leads arrive within six days of the click." | src/adpipe/source.py:11 | read LAG_WEIGHTS, days 0 to 6
- "A row without an expected field is set aside." | src/adpipe/pipeline.py:32 | read parse(); float() of a bad value is not caught at line 75
- "A conversion is counted once." | src/adpipe/schema.sql:13 | live page with pixel fires twice: 1085 conversions unchanged
- "Spend is summed before it meets lead quality." | src/adpipe/marts.sql:2 | read marts.sql
- "for up to 5 attempts per page" | src/adpipe/pipeline.py:11 | read fetch(); tests/test_pipeline.py gives up after the limit

## Not run
- None of the Try it steps. All were walked on the live address.

## Pictures
- pending

## Unsure
- None.
