# Claims

- "The model can add a finding, not remove one." | src/promptguard/api.py:88 | live: llm_semantic appeared beside the rule findings
- "Secret and personal data rules report a length, not the value." | src/promptguard/scan.py:50 | live: email and SSN shown as redacted with 16 and 11 characters
- "Recall is measured and printed." | bench/bench.py:40 | local: python bench/bench.py printed the table
- "High findings block." | src/promptguard/scan.py:30 | live: injection sample blocked at 0.85
- "A high or critical rule match blocks, and a lower one flags." | src/promptguard/scan.py:32 | tests passed
- "Allow, flag or block with a risk score from 0 to 1" | src/promptguard/rules.py:13 | live: scores 0.00, 0.85, 1.00
- "Press the example "benign"." | src/promptguard/static/index.html:500 | live: verdict allow
- "| Deterministic rules | 216 | 62 | 8 | 43 | 103 | 0.886 | 0.590 | 0.709 |" | bench/bench.py:40 | python bench/bench.py printed this row; tests/test_bench.py passed
- "It uses 216 labelled prompts in bench/dataset.jsonl." | bench/bench.py:16 | the file has 216 lines

## Not run
No Try it step was skipped. The Run it block was run in a fresh copy with the virtual environment made by uv, because this machine has no ensurepip.

## Pictures
Pending.

## Unsure
None.
