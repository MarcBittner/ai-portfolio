# Claims and how they were checked

- "Rules decide the verdict, and no model is called." | src/changegate/checks.py:148 | read the whole source; no client or outbound call. Local test client gave the same result on repeat runs
- "A pattern is easy to miss: a password written as a quoted dictionary key gets through." | src/changegate/checks.py:59 | POST /api/validate with {'password': 'hunter2222'} returned PASS, no findings
- "The description is checked against the findings." | src/changegate/checks.py:164 | ran the three samples; verdicts per claim matched
- "\"Includes tests\" holds for code with no test at all." | src/changegate/checks.py:157 | code "x = 1", description "Includes tests." returned holds
- "Not each finding blocks." | src/changegate/checks.py:169 | "hashlib.md5(x)" and "assert True" alone each returned PASS with one finding
- "Sample records are checked, for a few fields." | src/changegate/checks.py:100 | Observation resource passed; identifier as a plain string returned HTTP 500; gender as a list returned HTTP 500
- "Controls are suggested by similarity." | src/changegate/controls.py:74 | read the index; search returned scored paraphrases
- "A dependency that only opens a database satisfies it." | src/changegate/checks.py:49 | route with Depends(get_db) returned PASS
- "The two audit controls come first." | src/changegate/controls.py:74 | live demo Search returned AU-9 then AU-3
- "All the claims in its description are contradicted, and each finding shows the line." | src/changegate/checks.py:167 | live demo: 4 of 4 contradicted for the Java sample
- "Claims are matched by words, so \"no tests\" still counts as a claim about tests." | src/changegate/checks.py:157 | second reader: "This change has no tests." with assert True returned BLOCK

## Not run

- The pip install line was run in a virtual environment on Python 3.13, not 3.11.

## Pictures

Pending. docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing kept.
