# Claims

- "Findings and scores come from fixed rules." | src/attack_surface/narrative.py:176 | read; a model is called for the summary only
- "A provider's summary is kept only if its numbers come from the facts." | src/attack_surface/narrative.py:191 | tests/test_narrative.py stubbed model replies; ./run.sh test
- "The narrative endpoints report on the sample company." | src/attack_surface/api.py:56 | read all three narrative routes
- "A live scan sends its requests to certificate record services, not to your hosts." | src/attack_surface/ct.py:47 | read; ct.py holds the only lookups of a live scan
- "It shows the sample company going from 57 (grade D) to 77 (grade B) once its two critical findings are fixed." | src/attack_surface/scanner.py:80 | GET /report/diff on a local server: 57 D, 77 B
- "Live findings are low or medium only, so a completed scan does not score below 85." | src/attack_surface/scanner.py:33 | read; only one medium rule, low penalty capped at 12
- "If the services refuse the connection or return no names, the page shows 100 out of 100, grade A, with the error in the table." | src/attack_surface/scanner.py:105 | local server with the services blocked: A 100
- "Limits: at most 500 names are kept." | src/attack_surface/ct.py:18 | read
- "A surface of 40 names or more adds its own finding." | src/attack_surface/fingerprint.py:63 | stubbed lookup with 134 names showed the finding
- "Data: the sample company has 8 services on invented hosts under a reserved test domain." | src/attack_surface/data.py:29 | ./run.sh demo: across 8 subdomains
- "Tests: 65 pass offline." | tests/test_api.py:1 | ./run.sh test: 65 passed, 14 skipped
- "14 more run only against a running server." | tests/test_live_smoke.py:1 | ./run.sh test: 65 passed, 14 skipped

## Not run

- The live address: this session's network refuses the host. Steps 1 to 3 were run on a local server with a headless browser, step 4 with a request to the same server.
- A real certificate lookup: the network refuses both services. A stub lookup stood in for step 3.
- No real language model.
- `./run.sh smoke`.

## Pictures

pending

## Unsure

none
