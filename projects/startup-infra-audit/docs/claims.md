# Claims

- "Code finds the problems and writes the fixes." | src/infraaudit/rules.py:370 | ran the audit with no model; findings and patch appeared
- "A model is asked only for wording." | src/infraaudit/llm.py:105 | read the two callers: explain and brief
- "The limit: rules match text patterns, so a firewall open on ports 0 to 65535 in an AWS security group is not flagged." | src/infraaudit/rules.py:192 | scan() on that block returned no findings
- "A fix is re-scanned before it is kept." | src/infraaudit/audit.py:98 | applied fixes in the app; pytest applies each fixable one
- "It is refused if the finding's count does not drop or another finding appears." | src/infraaudit/audit.py:101 | read the condition
- "The limit: only these rules look, and a cleared finding does not prove the file is safe or valid." | src/infraaudit/audit.py:98 | the re-scan calls only scan()
- "Model text is checked for new digit runs." | src/infraaudit/llm.py:58 | pytest tests/test_llm.py
- "Each run of digits in the text to be shown must also appear in the facts sent." | src/infraaudit/llm.py:54 | read grounded()
- "The limit: numbers written other ways, reused numbers and false statements pass." | src/infraaudit/llm.py:58 | grounded("It costs a million dollars and 0 risk.", "port 0") returned True
- "Some findings get no automatic fix." | src/infraaudit/rules.py:315 | opened the piped download finding; button disabled
- "The limit: some offered fixes use bundled choices, such as a private address range." | src/infraaudit/rules.py:195 | read the fix
- "The totals show $420.48 a month off the bill and 300 CI minutes a week." | src/infraaudit/rules.py:215 | applied the two fixes in the app
- "You see scores and 23 findings in 7 files." | src/infraaudit/data.py:131 | pressed Audit the sample repo

## Not run

- Live address: refused by this session's network, so the Try it steps were run on a local server of the same code.
- A real model gateway: not available.

## Pictures

Pending. A script adds them.

## Unsure

Nothing.
