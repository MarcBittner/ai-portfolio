# Claims checked for README.md

- "A contributed log shipper adds 7 new problems on 3 cluster types." | src/chartmatrix/engine.py:98 | Pressed the button on localhost: request changes, 7 new problems on 3 cluster types
- "The Apply button checks its fix with another render." | src/chartmatrix/engine.py:60 | Pressed Apply on localhost: 6 of 6 install, 0 problems
- "A pass means these nine checks found nothing." | src/chartmatrix/checks.py:5 | Read the nine checks
- "For example, the memory check counts only requests written in Gi or Mi, so a request of 100G is not flagged." | src/chartmatrix/checks.py:45 | POSTed /api/check for k3s with 100G (no memory failure) and 100Gi (memory failure)
- "Only some failures carry such a note, and the triage reply offers values without it." | src/chartmatrix/llm.py:55 | Read the checks and the template
- "It chooses among up to four candidates from the matrix." | src/chartmatrix/llm.py:48 | Read the code; fake gateway pick Z fell back to keyword match
- "A reply is replaced by a template if it is empty, over 700 characters, or has a run of digits found in neither the issue nor each candidate's cluster name and reason." | src/chartmatrix/llm.py:60 | Fake gateway reply naming 9999 was replaced; second reader saw a 1,000 character reply replaced
- "A figure pieced together from digits found there, such as 30.26, gets through, as do numbers spelled as words." | src/chartmatrix/llm.py:61 | Fake gateway reply 'Delete all nine hundred volumes.' was shown
- "YAML aliases, unknown top-level keys and a section that is not a mapping are refused." | src/chartmatrix/engine.py:32 | POSTed an alias and an unknown key (422); pytest test_bad_values_are_refused
- "- **Privacy:** with a gateway set, triage sends the issue text, the candidate failures and the visitor's address to it." | src/chartmatrix/llm.py:74 | Read the request seen by the fake gateway
- "A response with null content makes the triage request fail." | src/chartmatrix/llm.py:82 | Fake gateway sent content null: HTTP 500

## Not run

- Try it on the live address: this session's network refuses it. The steps were run on localhost with `helm` v3.16.2 built from source and no model gateway.
- Run it: `helm` was built with `go install`, not installed by a package.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

None.
