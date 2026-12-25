# Claims

- "Rules go first." | src/estate/classify.py:67 | live plan: 7 of 12 hosts decided by rule
- "A note keyword beats the model." | src/estate/classify.py:93 | live: etl-01 model said ec2, keyword emr kept
- "A vague guess goes to a person." | src/estate/classify.py:97 | live: scoring-01 and legacy-fax sent to a person
- "A summary with new digits is thrown away." | src/estate/llm.py:58 | pytest test_summary_grounding
- "The generator is held to the same lint." | tests/test_core.py:71 | ran pytest: 30 passed; live badge 0 lint findings

## Not run

None. All Try it steps were done on the live address.

## Pictures

pending
