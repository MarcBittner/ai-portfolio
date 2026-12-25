# Claims

Line numbers are in this project's files. "App" means the live address driven with a browser script; "local" means the code called in Python.

- "Rules read the numbers." | src/osv/profile.py:100 | app: profile headed "numbers read by rules from the brief"
- "The limit: the patterns do not understand "not", so "without object lock" still adds object lock." | src/osv/profile.py:131 | local: that brief gave features ['object_lock']
- "A suggested feature needs a quote." | src/osv/profile.py:160 | pytest -q, 26 passed; app: a proposal was rejected
- "The limit: hints match inside words, so "We design a mobile app" passes as a hint for presigned URLs." | src/osv/profile.py:49 | local: merge_model accepted presigned_urls for that quote
- "Results come from real S3 requests." | src/osv/harness.py:61 | pytest -q; python -m osv.evaluate 17/17
- "A 501 NotImplemented answer inside a test made with boto3 is filed as a product gap, and other protocol errors there as configuration or workload problems." | src/osv/harness.py:197 | app: object lock showed 501 and product gap
- "The summary's digits are checked." | src/osv/llm.py:93 | local: "It needs 7 nodes." rejected, "Ready: 6 of 6 passed." accepted
- "On the live demo a model wrote "ready for a production review" about a blocked workload." | src/osv/llm.py:93 | app: training sample, Handover summary, returned that sentence
- "You see the sized workload, the criteria and the results: "Blocked on product gaps", 3 of 6 passed." | src/osv/plan.py:37 | app: backup sample showed 3 of 6
- "It reads "Ready for a production review", with a migration window of about 10.6 days." | src/osv/sizing.py:45 | app: media sample showed 10.6 days
- "Endpoint: in memory, 96 MiB in total and 40 MiB per object." | src/osv/s3store.py:20 | read MAX_TOTAL and MAX_OBJECT
- "in memory, 96 MiB in total and 40 MiB per object." | src/osv/s3store.py:20 | read MAX_TOTAL and MAX_OBJECT
- "Sizing: migration assumes a 10 Gbps link at 70% use." | src/osv/sizing.py:22 | read size(), link_gbps=10.0, efficiency 0.7
- "migration assumes a 10 Gbps link at 70% use." | src/osv/sizing.py:22 | read size(), link_gbps=10.0, efficiency 0.7
- "Eval: 8 hand-labelled briefs, three of them the samples." | src/osv/evaluate.py:20 | python -m osv.evaluate
- "8 hand-labelled briefs, three of them the samples." | src/osv/evaluate.py:20 | python -m osv.evaluate

## Not run

- Try it steps 1 to 5 were done on the live address, except typing an own brief in step 5, which was tried through the local API.
- The Run it block was run in a copy of the folder without a gateway. S3_VALIDATE_ENDPOINT was not tried.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- None.
