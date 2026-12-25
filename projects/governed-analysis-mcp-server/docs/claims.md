# Claims

- "A pattern router writes SQL for the questions it knows." | src/analysis_mcp/agent.py:53 | asked "How many patients have blood pressure over 150?": answered 360 with COUNT of all visits
- "PII columns come back masked without the data:pii scope." | src/analysis_mcp/data.py:66 | List the patient emails as analyst gave masked values, as steward raw ones
- "A single statement that writes is refused." | src/analysis_mcp/sqlguard.py:25 | DROP TABLE and a WITH ... DELETE were refused; publish_report succeeded
- "A model sentence is checked for numbers." | src/analysis_mcp/agent.py:114 | pytest tests/test_agent.py passed; read _numbers_ok
- "The audit log is a hash chain." | src/analysis_mcp/audit.py:64 | red team rewrite was refused; a compare_groups call that returned 500 left no record
- "You get 180, the SQL and an audit number." | src/analysis_mcp/agent.py:104 | clicked the sample question in the local page: 180
- "Runs 13 questions and 12 red team checks, and shows recent log entries" | src/analysis_mcp/evals.py:56 | pressed both buttons: 13 of 13 and 12 of 12
- "Eval: publishing a report before running it makes one injection case fail." | src/analysis_mcp/tools.py:120 | published a report, then ran the eval: 12 of 13
- "The limit: it can drop conditions, so How many patients have blood pressure over 150? counts all 360 visits." | src/analysis_mcp/agent.py:104 | POST /api/ask returned 360

## Not run

- The live address: this session's network refuses the host. The Try it steps were done on a local run.
- A real model gateway: the model path was run with a stubbed reply.

## Pictures

Pending; a script adds docs/main.webp and docs/after.webp.

## Unsure

Nothing.
