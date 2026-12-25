# Claims

Line numbers are in this project's files. "App" means the live address driven with a browser script; "local" means the code called in Python.

- "Code names the cause." | src/vsearch_agent/diagnose.py:119 | app: five channels diagnosed; the model guess differed on four and changed no verdict
- "The limit: the rules know four faults, and one of six generated ranking cases comes out as unclear." | src/vsearch_agent/diagnose.py:119 | ./run.sh eval: miss metric_mismatch seed 5 diagnosed unclear
- "A fix is ready only after it passes checks." | src/vsearch_agent/diagnose.py:193 | app: obvious fix on #customer-tenants failed and showed not ready
- "The fixed query and index must return enough rows that match the query's filter, hold recall of 0.8 or return the named article, and stay within 100 ms warm and 300 ms cold." | src/vsearch_agent/diagnose.py:193 | app: check table showed these limits
- "No docs example without a pass." | src/vsearch_agent/diagnose.py:263 | app: obvious fix replaced the example with "Not ready"
- "For the ranking and tokenizer faults the fix is in the index, so running the example still hits the old index." | src/vsearch_agent/api.py:106 | local: validate(fixed query, original index) failed for metric_mismatch and fts_tokenizer
- "Scores the diagnosis on generated customers" | src/vsearch_agent/evaluate.py:27 | app: Eval tab showed 30 cases
- "Only 3 of 10 rows survive a filter applied after the search, and the fix returns 10." | src/vsearch_agent/diagnose.py:139 | app: #customer-tenants showed 3 rows then 10
- "Latency model: 8 ms per round trip, plus a cost per cluster searched, row returned and kilobyte sent." | src/vsearch_agent/engine.py:79 | read latency()
- "8 ms per round trip, plus a cost per cluster searched, row returned and kilobyte sent." | src/vsearch_agent/engine.py:79 | read latency()
- "Customers: five are shown, one healthy and four with one planted fault." | src/vsearch_agent/customers.py:134 | app listed five channels
- "five are shown, one healthy and four with one planted fault." | src/vsearch_agent/customers.py:134 | app listed five channels
- "Eval: five customer kinds across six seeds." | src/vsearch_agent/evaluate.py:14 | ./run.sh eval
- "five customer kinds across six seeds." | src/vsearch_agent/evaluate.py:14 | ./run.sh eval

## Not run

- Try it steps 1 to 4 and the Run query and Eval actions were done on the live address. The query box was run unedited.
- The Run it block was run in a copy of the folder. ./run.sh serve was started for a few seconds and answered /health.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- None.
