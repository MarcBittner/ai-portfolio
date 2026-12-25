# Claims

- "The model writes prose, the code plans." | src/farm/report.py:48 | live report after applying C1 gave wrong reasons beside change ids, and was shown
- "An unknown change id rejects the report." | src/farm/report.py:82 | grounded(): "42" rejected; "Nine hundred million", "windows pool", "mac-arm" accepted
- "Apply waits for approval." | src/farm/planner.py:244 | live: Apply on proposed C1 showed "approval is required before apply"
- "A blocked change cannot be approved." | src/farm/data.py:13 | warm_min 19 passed at 29.7%, warm_min 20 blocked at 31.2%; approve of a blocked change gave 409
- "Long waits are tested a second way." | src/farm/detect.py:23 | live Analyze showed one cold start and one capacity finding
- "A cluster needs two or more tests failing at least five times more often there than elsewhere." | src/farm/flaky.py:112 | read
- "Six tests fail about half the time on one browser image, and four Android tests do the same when a worker is crowded." | src/farm/flaky.py:20 | live findings: 48.5% and 44.8%
- "A month is 900 runs plus the always-on workers, at invented hourly prices." | src/farm/data.py:10 | read

## Not run

- `uvicorn` from the Run it block: the API was driven with FastAPI's test client, and the steps on the live address.

## Pictures

- pending

## Unsure

- none
