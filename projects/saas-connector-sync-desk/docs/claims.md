# Claims

- "Code decides the causes and the numbers." | src/scsd/troubleshoot.py:12 | pytest diagnosis tests; live page
- "A note with an unknown figure is replaced." | src/scsd/brief.py:21 | read valid() and note()
- "A replayed page adds no duplicate rows." | src/scsd/sync.py:66 | all three providers, crash scenario: resilient 0 duplicate rows, naive 75
- "A partial copy is labelled." | src/scsd/posture.py:35 | pytest test_posture_marks_partial_view
- "Three invented providers with their rate limits, and six scenarios, five of them with faults" | src/scsd/sim.py:69 | live page
- "It renews an expired token once per run." | src/scsd/sync.py:66 | token-expiry scenario: resilient completes
- "It gives up with 62 percent of the files stored." | src/scsd/sim.py:12 | live page: naive storm run, 75 of 120 files

## Not run

- The Try it steps were run on the live address, steps 4 and 5 through the same buttons. `./run.sh setup`, `test` and `serve` were run in a copy. No model gateway was set locally.

## Pictures

- Pending: added by script.

## Unsure

- Nothing left unproved.
