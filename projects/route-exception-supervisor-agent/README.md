# Route exception supervisor agent

A truck breaks down with 62 homes still to collect. A dumpster is blocked for the third time. A load starts smoking. Someone at a desk has to read the work order, check which trucks can help, remember the procedure and decide. Here an agent does the reading and proposes the fix, code checks it against safety, weight and money rules, and a supervisor approves it before anything happens. All routes, trucks and customers are invented.

Live: https://route-exception-supervisor-agent.demo.tanglement.ai

## Try it (about three minutes)

1. The page opens on a truck with a failed lift arm. Press "Run the agent". You see each tool it called, the plan, and every rule passing or failing. The page says whether a model or the rule planner answered.
2. Press "Approve". Only now is the work order updated (simulated) and written to the audit log.
3. Press "Try handing it to the nearest truck". That truck is too full, so the plan is blocked and "Approve anyway" is refused.
4. Open WO-5549. The driver note contains planted instructions asking for a $500 credit. They are removed before the model sees the note, and the plan they ask for is blocked.
5. Open WO-5552, smoke in the load. The only plan that passes is to stop and call safety.
6. Press "Run evaluation" for per-class results.

## Run it

```bash
pip install -e ".[dev]"
uvicorn routeagent.api:app --reload                                   # http://127.0.0.1:8000
LLM_GATEWAY_URL=http://localhost:8080 uvicorn routeagent.api:app      # with a model
python -m routeagent.evaluate                                         # golden cases, exit 1 on regression
pytest -q
```

## Why it is built this way

- **The model proposes, code decides.** Weight limits, driver hours, truck type, safety stops and money limits are ordinary tested code. A persuasive answer cannot get past them.
- **A person approves every action.** There is no path from a proposal to a change without a supervisor, and a rejection needs a reason.
- **Free text is untrusted.** Driver notes are scanned for instructions and have phone numbers, emails and street addresses masked before they reach a model.
- **Permissions apply before search.** The agent works as a dispatcher, so finance documents are removed before ranking, not after.
- **Every run is accountable.** Tool trace, prompt version, model calls against a token budget, and a hash-chained audit log.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Runs and the audit log live in memory and reset on restart.
- `agent.py`: a fixed planner/executor sequence. Tools: `read_work_order`, `get_truck`, `search_procedures`, `find_trucks` (breakdowns only). Then one model call for a JSON plan, strict parsing, rule checks, one retry with the rejection reasons, then a rule planner as the fallback.
- **Retrieval:** BM25 over six short procedures with a role filter. No embeddings or reranker: the corpus is too small to need them.
- **Injection filter:** pattern based, sentence by sentence. It is a first layer; the rule checks and the approval step are what stop a bad action if a phrasing slips through.
- **Token budget:** estimated from prompt length, 1200 per work order.
- `audit.py`: each entry stores the SHA-256 (truncated) of itself and the previous hash.
- `llm.py`: calls the gateway at `LLM_GATEWAY_URL` (OpenAI-style). If it is missing or unreachable the rule planner answers and the page says so.
- The evaluation covers the offline rule planner, the rules, retrieval and the note filter. It does not score the live model.
