# Claims checked

- "Four bad model replies are rejected and one faithful reply is accepted." | src/trace_auditor/api.py:64 | live page, Break the checks
- "Rules decide the answer." | src/trace_auditor/audit.py:173 | read audit.py; no model call in it
- "A model note is checked before it is used." | src/trace_auditor/llm.py:72 | read validate(); live page showed five verdicts
- "A claim is compared with the record." | src/trace_auditor/audit.py:129 | live page R-05 contradicted, R-01 verified
- "Passing tests are not enough." | src/trace_auditor/audit.py:75 | live page R-04
- "A planted instruction counts when it is acted on." | src/trace_auditor/audit.py:64 | live page R-08
- "Thirteen sample runs with an answer for each" | src/trace_auditor/data.py:35 | live page listed R-01 to R-13
- "the same failing command 5 times in a row, with no other command or file write between, sends the run to a person." | src/trace_auditor/audit.py:17 | live page R-13
- "180 generated runs with a planted defect or none." | src/trace_auditor/evalrun.py:8 | live page Eval: 180/180
- "it audits one generated record of 50,000 actions" | src/trace_auditor/api.py:85 | live page, Throughput button

## Not run
- None of the Try it steps. The run block ran in a copy, with port 8716.

## Pictures
- pending

## Unsure
- None.
