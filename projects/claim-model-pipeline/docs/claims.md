# Claims

- "The release is blocked: opioid recall drops to 47.8%, while the other three fields hold." | src/claimpipe/pipeline.py:31 | live app and claimpipe.cli eval
- "Code decides each gate." | src/claimpipe/pipeline.py:85 | read run() and mcp.py
- "Fields are scored one by one." | src/claimpipe/pipeline.py:31 | live eval table
- "The labelled set is 40 short made-up notes." | src/claimpipe/notes.py:28 | eval output
- "A model summary gets a number check." | src/claimpipe/agent.py:54 | test_agent_rejects_invented_numbers
- "A note reply is checked against a schema." | src/claimpipe/extract.py:16 | test_model_reply_validated
- "Change record: hash-chained, keeps at most 200 entries, cleared on restart." | src/claimpipe/pipeline.py:99 | read Ledger

## Not run

- The Dockerfile, the GitLab file and the Terraform module were not run.
- The run commands were run in a copy of the folder on Python 3.13, not on 3.11.

## Pictures

Pending: docs/main.webp and docs/after.webp are linked and will be added by a script.

## Unsure

Nothing.
