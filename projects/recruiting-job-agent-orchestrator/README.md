# recruiting-job-agent-orchestrator

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

A recruiting team opens a search and the pipeline stalls: too few candidates sourced, candidates not replying, interviews not booked. This demo shows one Job Agent that owns the search. It reads the funnel, finds the bottleneck, hands the fix to a specialist agent (sourcing, outreach or interview scheduling), checks whether the fix worked, remembers what failed so it does not repeat it, and never contacts a candidate without a recruiter's approval. Agents start with no freedom and earn more only after a clean record.

**Live:** https://recruiting-job-agent-orchestrator.demo.tanglement.ai. The recruiting environment is simulated and all data is synthetic.

## Try it in three minutes

1. Pick **Low replies** and press **Analyze the sample search**. The Job Agent finds that 4 of 80 contacted candidates replied, against a floor of 15 percent, and plans an outreach strategy. Press **Explain**: the label says which model wrote the sentence.
2. Press **Run the agent** first: it is refused, because this agent contacts candidates. Type a name, press **Approve**, then **Run the agent**. The first strategy lifts replies to 12 percent, which is still below the floor. The card now shows the next strategy, and the **Memory** tab says the first one failed. Approve and run again: it clears.
3. Open **Events**: the plan, the specialist agent's call, the check that the finding cleared, and the memory write, in order.
4. Pick **Stalled scheduling**. The calendar tool times out on its first call. The **Events** tab shows the error, the retry under the same key, and exactly one booking.
5. Pick **Thin pipeline**. Sourcing touches no candidate, but still needs approval at level 1. Approve and run two strategies, then open **Agents** and press **Promote to level 2**: from then on sourcing plans run without approval. Outreach and scheduling never do.
6. Press **Reject** on any plan, then open **Memory**: your reason is stored with emails and phone numbers masked, and the next plan uses a different strategy.
7. Open **Audit** for the hash-chained record of every approval and run, and **Eval** for the answer-key results. Or paste your own search on **Bring your data**.

## Why it is built this way

- Code decides, the model narrates. Thresholds, strategy choice, approval and promotion are plain tested functions. The model's sentence is shown only if every number in it appears in the facts.
- The agent adapts from evidence. A strategy that did not clear the finding is written to shared memory and never proposed again for that search.
- Autonomy is earned and capped. Two approved runs and no rejection unlock level 2, and level 2 never covers an action that contacts a candidate.
- Retries are safe. Each run carries an idempotency key, so a retried booking does not book twice.

## Run it

```bash
cd projects/recruiting-job-agent-orchestrator
pip install -e ".[dev]"
uvicorn jobagent.api:app --port 8030      # open http://127.0.0.1:8030
pytest -q
python -m jobagent.evaluate               # rewrites eval-report.md, exit 1 below the floors
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model explanations.

## Technical details

- **Input.** One search as JSON: `search`, `target` (sourced, reply_floor, max_wait_days), `funnel`, `waiting`, `memory`, and `world`, the simulated outcome of each agent strategy.
- **Rules** (`engine.py`): `JA-PIPE-001` fewer than half the target sourced; `JA-REPLY-001` reply rate below the floor once 20 are contacted; `JA-WAIT-001` replied candidates waiting beyond the limit. Each maps to one specialist agent and an ordered list of strategies. Thresholds are exclusive: exactly on the line passes.
- **Loop** (`session.py`): diagnose, plan, approval check, specialist run, re-diagnose to verify, write the result to memory. Events (`plan.accepted`, `agent.start`, `tool.error`, `retry`, `tool.ok`, `verify`, `memory.write`) go to an ordered log.
- **Memory** is per search and shared by all agents. Each agent's prompt context is its own last five entries. Free-text notes are masked for emails and phone numbers before storage.
- **Autonomy.** Level 1: every action needs approval. Level 2: actions that touch no candidate run without approval. Promotion needs 2 approved runs and 0 rejections.
- **Model path.** One call per finding to `{LLM_GATEWAY_URL}/v1/chat/completions`, `max_tokens` 60. On a gateway error, an offline tier or an ungrounded reply, a template is used and labelled.
- **Eval** (`evaluate.py`, `eval-report.md`): per-rule precision and recall on labelled samples, plus a loop check that every sample search ends clean in at most 4 ticks with no duplicate effect. The tests break a rule on purpose to prove the eval fails.
- **Limits.** The environment is simulated; no ATS, calendar or mail system is called. Session state is in memory (200 sessions, least recently used evicted). Uploads are capped at 200 KB and the page renders text with `textContent` only.
- **Stack.** Python 3.11, FastAPI, a single static page. One container, `$PORT`, `GET /health`, 192 MB.
