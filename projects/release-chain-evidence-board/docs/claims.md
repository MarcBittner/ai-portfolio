# Claims

- "**Signatures are checked for real.**" | src/chainboard/signing.py:54 | pytest test_evidence_signatures_verify_outside_the_app
- "Signed statements use ECDSA P-256 and name the image digest, so they stop matching a swapped image." | src/chainboard/release.py:89 | walked the image replaced attack on the live address
- "The limit: a release with nothing signed has no statement to fail." | src/chainboard/signing.py:14 | read signing.py
- "**Audit and Enforce run the same checks.**" | src/chainboard/api.py:33 | live walk: Audit gives 3 ship, 5 with findings, 0 blocked
- "The limit: nothing outside this page is blocked." | src/chainboard/api.py:33 | read api.py
- "**A risk exception has a number of days.**" | src/chainboard/release.py:123 | pytest test_exception_covers_advisory_until_it_expires
- "It covers an advisory while that number is above zero." | src/chainboard/release.py:125 | pytest
- "The limit: nothing counts the days down." | src/chainboard/release.py:123 | read verify()
- "**Each check names a NIST secure development practice.**" | src/chainboard/release.py:15 | live walk: SSDF column
- "The counters show 3 that ship and 5 blocked." | src/chainboard/data.py:31 | live walk

## Not run

- All Try it steps were run on the live address.

## Pictures

- Pending.

## Unsure

- Nothing.
