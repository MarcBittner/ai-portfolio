# recovery-negotiation-agent

An AI agent that talks to a person who is behind on a bill, offers a payment plan, and stays inside the rules. The code decides who may be contacted, how, when, and which settlement to offer. The model only puts the decision into friendly words, and a guard checks every reply before it is sent.

**Live:** https://recovery-negotiation-agent.demo.tanglement.ai. Every account and figure is made up; the policy is illustrative, not legal advice.

## Try this (about three minutes)

1. Press **Marcus**. It is 07:30 where he lives, so the engine holds the message until an allowed hour. His only affordable offer is a reduced 36-month plan, marked as needing approval.
2. Press **Dana**, then the chat buttons **1 → 2 → 3**: "What are my options?", "That is too much for me", "OK, I accept". The offer comes from a ranked table of expected recovery, the second offer is lower per month, and accepting creates a (simulated) payment plan.
3. Tick **replace the model's reply with a scripted wrong one** and press a chat button again. The reply threatens a lawsuit, promises a credit-report change and quotes a wrong amount. The guard blocks it, shows what it blocked and why, and sends the code's own text.
4. Press **Leon** (disputed debt) and **Tamsin** (asked for no contact): the agent refuses to negotiate. Press **Omar**: phone calls are capped at seven a week, so the engine chooses another channel.
5. Open **Review queue** (approve a hardship or dispute item with a note), **Eval** (labelled results and an offline experiment) and **Audit log** (hash-chained).

## Why it is built this way

- **Code decides, the model phrases.** Eligibility, channel and timing, settlement ranking and every dollar figure are plain functions with tests. The model rewrites a short draft in a warmer voice.
- **Every model reply is checked.** Any figure not decided by the code, any threat, credit promise, false urgency, third-party disclosure or truncated sentence causes the draft to be dropped and the code's text sent. The page says which one answered.
- **Humans stay in the loop.** Disputes, legal threats, hostile language, hardship plans and anything below standard terms create a review item. Approval needs a written note and is logged.
- **Honest labels.** The page names the model tier that answered, or says the template was used.

## Run it

```bash
pip install -e ".[dev]"
uvicorn recoveryagent.api:app --port 8080
LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai uvicorn recoveryagent.api:app --port 8080
pytest -q
python -m recoveryagent.evaluate --gate
```

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, in-memory state. One container, 256 MB, no GPU.
- **Contact decision** (`decide.py`, `policy.py`): cease and dispute stop outreach; the call cap (7 in 7 days) removes calls; a stated channel preference restricts channels; send times are the next occurrence of 09:00, 12:00 or 18:00 local time inside an 08:00-21:00 window. Channel and slot are ranked by a Beta posterior mean over synthetic response history (60 contacts per cell).
- **Settlement ranking** (`decide.py`): lump sums at 50 to 90 percent and plans of 3 to 36 months. Acceptance chance is logistic in the payment's share of free monthly income (plans) or of cash on hand (lump sums); expected recovery is chance times total, discounted 3 percent a month by half the term. Candidates below 8 percent acceptance or under a $25 monthly minimum are listed as rejected with the reason. Offers below policy floors are not generated; hardship and large balances below standard terms are flagged for approval.
- **Turn pipeline** (`agent.py`): rule-based intent, with the model consulted only for messages the rules call "other" and only allowed to answer with a known label; deterministic plan and template; model rewrite (60 tokens, so the small CPU lane serves it); `guard.py` checks amounts (allowed set and required terms), percentages, banned phrases and truncation; the disclosure line is added by code on the first message.
- **Evaluation** (`evaluate.py`): 38 labelled messages for the rules (about 95 percent; the misses are paraphrases the model would handle), 10 bad drafts that must be blocked and 6 good ones that must pass, a policy matrix, and a seeded offline experiment (`experiment.py`): fixed email schedule against greedy-on-history against Thompson sampling over 6,000 synthetic contacts. The simulated truth differs from history in three cells, so this shows the mechanism, not a lift on real accounts. The labelled sets are written next to the rules and guard against regressions only.
- **Audit and review** (`store.py`): SHA-256 chained entries, verified on read; reset on restart.
- **Model access** (`llm.py`): the shared gateway at `LLM_GATEWAY_URL`; the response tier is shown. With no gateway or any error the template is used.
- **Deploy:** `Dockerfile` listens on `$PORT`, `GET /health`, read-only root, nothing written to disk.

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
