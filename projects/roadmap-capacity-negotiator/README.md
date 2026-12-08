# roadmap-capacity-negotiator

An engineering head's hardest quarterly job is saying what fits. Sales wants a new source connector, compliance has a hard deadline, support wants a validator, the CTO wants an AI feature, and one team has already spent its reliability error budget. This demo is that quarter as a working planner: five teams, thirteen requests, and a plan that shows what is committed, what is deferred, what misses a deadline and whether to hire. A language model sorts incoming requests and drafts the replies; code checks every draft.

The company is made up: a streaming data-replication platform with connector, runtime, control-plane, transform and AI teams. Nothing is real.

**Live:** https://roadmap-capacity-negotiator.demo.tanglement.ai

## Try it (about three minutes)

1. **Quarter plan.** Connectors has 70 engineer-weeks, loses 9 to sev1/sev2 bugs, 11 to on-call and 15 to a reliability hold because its error budget is at 140%. Tick **Runtime loses an engineer**: the encryption work for regulated customers now misses its week-9 deadline by one week, and the plan is flagged.
2. Tick **Take Connectors' bug reserve to fund more features** (and untick the first one). The warehouse validator request now fits, and the plan is **blocked**: fixing sev1/sev2 bugs first is a rule, not a trade-off.
3. Tick **Connectors capture-lag fix lands**: the reliability hold goes away and the warehouse merge is committed.
4. Press **Draft reply** on a deferred request. The model words one sentence to the requester. Code rejects a reply that names the wrong function, invents a number or promises a date, and the page shows the rejected text.
5. **Intake a request.** Pick the first sample ($1.2M at stake, ordering guarantees on a database capture) and press **Sort it**. A keyword baseline and the model each choose a team and a size; the plan reflows and shows the Oracle capture work being bumped.
6. **Board note** drafts two sentences for the board. It is rejected if it contradicts the hiring decision or leaves out the reliability hold.
7. **Check the checks** lists the planner cases, the intake accuracy of the keyword baseline on a held-out set, and the draft guards.

## Why it is built this way

- **Code decides, the model drafts.** Capacity, commitments, deadline misses, the hiring verdict and the policy block are plain functions. The model sorts and words; it never changes a number.
- **The hiring decision includes "no".** A team is only recommended for a hire when high-value work is unfunded now, the same size of work is queued next quarter (not a one-quarter spike) and its error budget is not already spent. At most one hire per quarter.
- **Constraints surface early.** A deadline miss shows up the moment a scenario changes capacity, with the number of weeks.
- **Honest labels.** The page names the tier of model that answered. Offline or failed model steps leave the plain text standing. The keyword baseline was written against one set, so its score on that set is not reported as accuracy; the held-out set is.
- **Small on purpose.** One container, no database; ticked scenarios live in the browser.

## Technical details

- Python 3.11, FastAPI, one static page. API: `GET /health`, `POST /api/plan` (body: scenario names), `POST /api/intake`, `POST /api/reply/{request}`, `POST /api/board`, `GET /api/job/{id}`, `GET /api/check`, `GET /api/metrics`.
- Planner (`engine.py`): per team, available = capacity - sev1/sev2 bug weeks - on-call share - reliability hold (30% of the remainder when error-budget burn exceeds 100%). Requests with hard deadlines go first by deadline, then by dollars per week. Each team works serially at its available weeks per calendar week; a dependent request starts after its prerequisite ends; a request is committed only if it finishes inside 13 weeks. Not committed means deferred, with the reason.
- Hiring: a team is eligible if deferred requests worth at least $15k per week total at least 9 weeks (one engineer-quarter of net time), its burn is under 100% and next quarter's queued high-value work is at least 9 weeks.
- Intake: the model must answer `team=<one of five>; size=<S|M|L>`, parsed with a strict pattern; sizes map to 6, 14 or 26 weeks. An invalid answer is rejected and the baseline stands.
- Draft checks (`draft.py`): the reply must start with the requester's function, say it is deferred and contain no figure absent from the facts or any promise word; the board note must contain only figures from the facts, agree with the hiring verdict by name, and mention the reliability hold and any policy block.
- Model access goes through the shared llm-gateway (`LLM_GATEWAY_URL`), temperature 0, small token limits, polled as a background job.
- Tests: `pip install -e ".[dev]" && ruff check src tests && pytest -q`.
