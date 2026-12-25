# Claims

- "Code decides and the model only rewords." | src/secbase/llm.py:84 | local run without a gateway showed the same findings
- "Rules, drift, fix options and ranking are plain functions." | src/secbase/rules.py:1 | read rules.py, remediate.py and site.py
- "The optional note from a model is dropped if it holds a run of digits not found in the facts or words such as \"has been\"." | src/secbase/llm.py:34 | tests/test_core.py passed; read grounded()
- "The limit: numbers written as words and other wordings of a claim can pass." | src/secbase/llm.py:34 | read grounded() and its pattern
- "Each fix option is tested before it is offered." | src/secbase/remediate.py:1 | local: each option showed cleared and new findings
- "It is applied to a copy of the setup and the rules run again." | src/secbase/remediate.py:24 | read apply() and assess()
- "The limit: which options disrupt every district, and how many services, is written by hand in the code." | src/secbase/remediate.py:39 | read _opt() calls
- "A blocked option cannot be approved." | src/secbase/actions.py:42 | local: blocked option refused; decide() rebuilds options server side
- "The gate allows at most 50 districts disrupted, one service touched and a change that can be undone." | src/secbase/remediate.py:12 | local: 2000 districts blocked
- "The limit: the approver name is typed text and nobody is signed in." | src/secbase/actions.py:44 | local: empty name refused, "Sam" accepted
- "Approvals and rejections are chained by hash." | src/secbase/actions.py:52 | local: audit table showed hash after previous
- "The limit: refused attempts are not logged and the log is held in memory." | src/secbase/actions.py:42 | read decide(): raises before append
- "The pipeline checks the first group after apply." | src/secbase/pipeline.py:37 | local: 2.4.1 run rolled back at verify
- "1. Review the estate" | src/secbase/static/index.html:1 | tab label seen in the run

## Not run

- `uvicorn` on port 8060: run on other ports.
- The model gateway, and the Docker image build.

## Pictures

Pending; a script adds them. There is no live address: the old host redirects to the repository.

## Unsure

None.
