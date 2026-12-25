# Claims

- "Runs 24 checks grouped into six gates and shows whether deploy can be approved" | src/agent_pipeline/checks.py:28 | ./run.sh test (58 passed); live page shows six gates
- "Code decides findings, patches and blast radius." | src/agent_pipeline/plan.py:1 | read plan.py; live page gave the same numbers with the model box ticked
- "Apply needs an approval first." | src/agent_pipeline/plan.py:168 | read apply(): raises unless state is approved; ./run.sh test
- "The server refuses to apply a proposal that was not approved, and refuses to approve a blocked one." | src/agent_pipeline/plan.py:153 | read approve() and apply(); ./run.sh test
- "An outdated proposal is refused." | src/agent_pipeline/plan.py:171 | read apply(): hashes of the changed files are compared
- "The limit counts resources." | src/agent_pipeline/plan.py:75 | live page: AUTH-ALG shows 0 of 12
- "An edit to the workflow, login code or agent manifest counts as 0 instances and passes the limit." | src/agent_pipeline/plan.py:75 | live page: AUTH-ALG and CI-OIDC show 0/12
- "The eval re-checks patched files." | src/agent_pipeline/evaluate.py:30 | ./run.sh eval, gate PASS
- "The proposal is blocked at 33 resource instances against a limit of 12, and a smaller slice for dev alone is offered." | src/agent_pipeline/plan.py:19 | pressed 3 on the live page
- "Press **4. Approve and apply a fix**. The first fix that fits is applied, the score goes from 52 to 64" | src/agent_pipeline/static/index.html:1 | pressed 4 on the live page
- "the server keeps the 300 most recently used session copies in memory." | src/agent_pipeline/plan.py:119 | read Store

## Not run
- nothing: the Try it steps were run on the live address; setup, test, eval and demo in a copy

## Pictures
- pending, added by the picture program
