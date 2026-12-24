# Claims

Run on a local copy, Python 3.12. pytest: 15 passed. terraform 1.9.8 validate on the sample plan (ExpressRoute and VPN): valid. PowerShell 7.4.6 parser on the three wave scripts: 0 errors.

- "Rules make the plan." | src/vazmig/planner.py:11 | pytest, test_targets_follow_the_rules, with no model configured
- "The answer is thrown away unless the quoted words appear in the note." | src/vazmig/llm.py:41 | pytest, test_note_answer_must_quote_the_note
- "A number in digits, or a listed server, that is absent from the facts gets the text thrown away." | src/vazmig/llm.py:70 | pytest, test_summary_with_an_invented_number_or_machine_is_rejected
- "The script refuses cutover until those are approved." | src/vazmig/runbook.py:35 | script text read; parsed, not run against Azure
