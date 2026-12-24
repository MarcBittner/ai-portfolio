# Claims checked
- "summarizer-agent is red with a score of 48, a burn rate of 2.67x" | src/opsdesk/reliability.py:38 | ran scorecard(): 48, 2.67, 50 percent failed deploys
- "a token quota that is about 30 days away" | src/opsdesk/observability.py:55 | ran warnings(): quota in about 30 days
- "Overdue CVEs go from 2 to 4 and overdue secrets from 1 to 3" | src/opsdesk/hygiene.py:48 | ran summary(0) and summary(30)
- "One score ranks the workloads." | src/opsdesk/reliability.py:38 | ran scorecard(), sorted by score
- "Most warnings come from trends." | src/opsdesk/observability.py:36 | ran warnings(); read the thresholds
- "Deadlines turn findings into dates." | src/opsdesk/hygiene.py:13 | ran plan(0), plan(30), plan(60)
- "No model is used." | src/opsdesk/fleet.py:57 | read the code; 8 tests passed
- "five workloads, six vulnerabilities, four secrets, four maintenance items" | src/opsdesk/fleet.py:9 | counted the lists
- "the app stores nothing that a visitor sends" | src/opsdesk/api.py:18 | read api.py: GET endpoints only

## Not run
- Try it steps in a browser: no live address; the same functions were run directly.

## Pictures
- Pending, added by script.

## Unsure
- None.
