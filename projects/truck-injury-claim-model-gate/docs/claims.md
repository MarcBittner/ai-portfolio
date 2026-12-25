# Claims

- "Code decides each gate." | src/claimpipe/pipeline.py:86 | ran all four releases; statuses come from the gate functions only
- "The model picks what to read and writes a summary; its tools only read." | src/claimpipe/mcp.py:25 | tools/list: four get_ tools, tests/test_pipeline.py checks none approves or deploys
- "Fields are scored one by one." | src/claimpipe/pipeline.py:36 | run of opioid-regression: opioid accuracy 100.0% to 70.0%
- "Here the shortened drug list leaves opioid recall at 47.8%." | src/claimpipe/pipeline.py:45 | live demo, Drug list cleanup, Run pipeline: 47.8%
- "Accuracy may drop at most 2 points per field, and each flag needs at least 95% recall." | src/claimpipe/pipeline.py:13 | constants MAX_DROP and RECALL_FLOOR
- "Model output is checked before use." | src/claimpipe/agent.py:66 | tests: reply "99999 ms" rejected; offline run used rule order
- "The author cannot approve their own change." | src/claimpipe/pipeline.py:127 | approved as dana and "Dana " refused, lee accepted
- "four prepared releases, each with a one-line description of what changed." | src/claimpipe/releases.py:23 | counted RELEASES
- "Longer extraction prompt passes two gates and is rolled back at 25% of traffic." | src/claimpipe/releases.py:31 | live demo run: rolled back at 25%
- "The record keeps the latest 200 recorded approval attempts in memory, and the page shows the last 8." | src/claimpipe/pipeline.py:110 | read in code (api.py get_ledger returns the last 8)
- "Other wide grants, such as an inline ingress block, a resource ending in a star or an IPv6 opening, pass it." | src/claimpipe/pipeline.py:65 | scan_plan on a plan with "arn:aws:s3:::*" and ::/0: no findings

## Not run

Nothing: the Try it steps were walked on the live demo, the commands in a new virtual environment.

## Pictures

Pending.

## Unsure

Nothing kept.
