# Claims checked for this README

- "Code decides whether to answer." | src/sqa/answer.py:145 | pytest; live demo abstained on FedRAMP
- "Old sources are not trusted." | src/sqa/answer.py:151 | live demo: the subprocessor question went to review for a 14 month old source
- "Model drafts are screened." | src/sqa/answer.py:185 | live demo draft passed; pytest
- "It works without a model." | src/sqa/gateway.py:14 | python -m sqa.evaluation runs with no gateway
- "Eval limit: 38 questions, 30 answerable and 8 not, on a small invented set." | src/sqa/evaluation.py:72 | counted eval_set.json; live demo Eval tab
- "By score alone it can answer from 0.62, goes to review from 0.45 and abstains below that." | src/sqa/answer.py:11 | read thresholds
- "it is no more than 365 days old" | src/sqa/kb.py:10 | live demo: the 2024 TLS answer was not reused
- "Four retrieval setups compared on 38 labelled questions, and a pass or fail gate" | src/sqa/evaluation.py:72 | counted eval_set.json: 38; live demo Eval tab

## Not run

- Docker image: not built on purpose.

## Pictures

Pending, added by script.

## Unsure

None.
