# Claims, for the reviewer

- "Some personal data is masked before a prompt reaches a model." | src/quorum/governance.py:41 | governance.redact on samples: a@b.com, 415.555.0142, acct 1234567 masked; "4111 1111 1111 1111", "+44 20 7946 0958" and a name with a street unchanged
- "A reply of the wrong shape can end the run with an error, and text that is not JSON can give a report with no risks." | src/quorum/agent.py:88 | stubbed gateway replying "I cannot help": msa-001 gave 0 risks
- "A model call that errors moves on to the next provider, then to built-in rules." | src/quorum/llm.py:252 | stubbed gateway raising OSError: provider offline, 3 risks
- "A clause extractor, then five risk scorers, then a redline drafter" | src/quorum/workflows.py:224 | live app run: 7 steps in that order
- "It counts findings, keeping one per clause number and class." | src/quorum/workflows.py:154 | read in code; tests/test_workflows.py
- "three sample contracts with planted risky clauses" | src/quorum/data.py:47 | /health reports contracts 3

## Not run

None of the Try it steps. All were done on the live address with a browser (step 5 with the auto mode, which used a gateway model).
`./run.sh setup`, `demo`, `test` (62 passed, 10 skipped) and `serve` were run on a copy of the folder with Python 3.13. `./run.sh eval` printed precision 1.0 and recall 1.0.
The check ran with --no-net: github.com pages answer 403 from this session.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp.

## Unsure

Nothing kept that was not tried or read in the code.
