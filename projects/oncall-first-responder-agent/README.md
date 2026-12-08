# On-call first responder agent

A page fires at 3 a.m. This agent does the first-line work: it chooses what to check, proves a root cause or says it cannot, raises severity only with that proof, and rolls back the deploy it blamed only if the owning team has earned that.

Live: https://oncall-first-responder-agent.demo.tanglement.ai

## Try it (3 minutes)

1. Open the page. `page-101` is already selected. Press **Run the responder**. The checks appear in order, with who chose each one. The deploy is proven at fault, severity goes up, and the rollback runs without waking anyone, because this team has a long clean record.
2. Select `page-106` and run it. Same kind of fault, different team: the rollback waits for you to approve or reject it.
3. Select `page-105` and run it. Nothing reaches the proof bar, so it does not guess, does not escalate, and wakes a person with what it ruled out.
4. Read the trust table and the replay eval below. Change the model price to see what a page costs.

All services, teams and incidents are made up. Nothing outside the app is touched; every action is simulated.

## Why it is built this way

- **The model suggests, code decides.** A model may pick the next check and write the analysis. Its choice must name one open check, and its analysis must cite evidence that exists. Otherwise the built-in path answers, and the page says so.
- **Trust is earned per team.** Autonomy comes from how often the agent's past root causes were confirmed. A short perfect record is not enough, and one wrong rollback drops the team to proposals only.
- **Rolling out to more teams is a number, not a debate.** The trust table shows what each team is missing.
- **Cost is on every page.** Token spend plus check time, next to the cost of waking someone.

## Technical details

Python 3.11, FastAPI, one static page, no database.

```
pip install -e .[dev]
uvicorn firstline.api:app --port 8080
python -m firstline.evaluate    # replays every labelled page; non-zero exit if the gate fails
pytest -q && ruff check src tests
```

- `agent.py`: investigation loop, proof rule (leading cause scores at least 5 and leads by 3), trust ladder (95% Wilson lower bound: 70% for approval-gated rollback, 82% to act alone), severity rule, cost.
- `incidents.py`: synthetic pages and the read-only checks they answer. Check weights are hand-set, so the eval shows the planner and the safety rules behave as designed, not how accurate such an agent would be on real incidents.
- `LLM_GATEWAY_URL`: any OpenAI-compatible endpoint. Unset, the app runs fully offline. At most two model calls per run.
- The dollar figures (check time per minute, cost of waking a person) are stated assumptions in `agent.py`, and token counts are estimates.
