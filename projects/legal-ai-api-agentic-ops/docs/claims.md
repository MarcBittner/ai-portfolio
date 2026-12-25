# Claims

- "Code decides first, the model gives a second reading." | src/agentspans/runbooks.py:23 | live investigate on three scenarios
- "A reply is checked before it counts." | src/agentspans/diagnosis_llm.py:36 | pytest test_model_answer_is_checked
- "A disagreeing model hands the choice to a person." | src/agentspans/runbooks.py:28 | pytest test_model_disagreement_stops_the_automatic_run
- "Model and prompt changes wait." | src/agentspans/runbooks.py:11 | live: loop and slow model show Approve and Reject
- "Its reply can stop an automatic run, but cannot start one the rules would not." | src/agentspans/runbooks.py:23 | read plan()
- "Alerts: failed runs that burn a 98% success target too fast, or cost per run at least doubled." | src/agentspans/analyze.py:7 | read constants
- "48 seeded hours, 12 per case, the faulty ones at four strengths, all diagnosed correctly." | src/agentspans/evaluate.py:18 | ran python -m agentspans.evaluate: 12/12 four times
- "they assume 2 billion spans a day at $0.30 per million." | src/agentspans/analyze.py:165 | live sampling section
- "holds the last 100 entries, shows the last 8, and is shared by all visitors." | src/agentspans/api.py:12 | read

## Not run

- `pip install -e '.[dev]'` was run with uv; tests 17 passed.

## Pictures

pending
