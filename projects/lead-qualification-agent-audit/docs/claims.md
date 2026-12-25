# Claims

- "Code decides for the guarded agent." | src/leadaudit/policy.py:26 | local run: L09 guarded declined although the model said qualified
- "A short policy checks state, home type, residence, value and at least 30% equity after rounding." | src/leadaudit/policy.py:26 | read decide()
- "The guarded agent checks model fields against the text." | src/leadaudit/text.py:97 | live run: L06 dropped the invented mortgage
- "The guarded agent redacts some identifiers." | src/leadaudit/text.py:40 | live L12 removed ssn and phone; redact() on undelimited numbers kept them
- "An outage falls back to the rules." | src/leadaudit/agent.py:121 | L21 run: guarded QUALIFY, trusting LOST; a None reply raised TypeError
- "Both agents qualify it." | src/leadaudit/leads.py:20 | offline run of L01
- "Scores 26 invented leads across 8 classes, one of them with no failure" | src/leadaudit/evaluate.py:22 | ./run.sh eval
- "In the offline eval the guarded agent qualifies all three such leads." | src/leadaudit/evaluate.py:11 | ./run.sh eval: partial_total 0 of 3
- "inquiries are cut at 1,200 characters." | src/leadaudit/agent.py:183 | read run()

## Not run

- `./run.sh setup` cannot make a pip environment on this machine; the same environment was made with `uv`, and `./run.sh test` and `eval` were run in it.

## Pictures

Pending.

## Unsure

None.
