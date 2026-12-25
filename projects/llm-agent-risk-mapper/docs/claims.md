# Claims

- "Rules in code raise the findings." | src/riskmap/agents.py:88 | review() run with no gateway: same 10 findings; a manifest with a tool network: internet, sensitive reads and untrusted input gave no findings
- "The summary's number check is narrow." | src/riskmap/llm.py:39 | llm.grounded: "There are 8 findings." False, 601 characters False, "All ten findings must be fixed." True
- "A fix is checked before it is marked." | src/riskmap/agents.py:179 | live page: each support triage finding shows Fix re-checked
- "The message scan uses no model." | src/riskmap/prompts.py:64 | 15 rules listed; a reworded attack gave allow; an sk- key scanned as input gave allow
- "Its 15 pattern rules are the whole test." | src/riskmap/prompts.py:31 | counted RULES
- "with the four that have no rule and why" | src/riskmap/coverage.py:19 | live Coverage screen: LLM03, 04, 08, 09
- "It catches 12 of the 14 attacks" | src/riskmap/evaluate.py:80 | live Eval screen: tp 12, fn 2, fp 0

## Not run
None of the Try it steps. They were pressed on the live address with headless Chromium. No model gateway was run locally.

## Pictures
pending

## Unsure
None.
