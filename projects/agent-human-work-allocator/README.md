# agent-human-work-allocator

An engineering head running a team that works with coding agents has one scarce resource, and it is not the agents: it is the hours of people who review and fix what the agents write. This demo is one four-week window for a made-up small-business liability insurer: six engineers, a pool of agent runs, fourteen competing work items across underwriting, claims, the broker portal and compliance evidence. Code decides who does each item, checks it against data-class controls and commits what fits. A language model sorts incoming requests and drafts a board note; code checks both.

Nothing here is real data.

**Live:** https://agent-human-work-allocator.demo.tanglement.ai

## Try it (about three minutes)

1. **Allocation** opens on the base plan: 11 of 14 items committed, 268 of 270 engineer hours used. The limit is engineer hours (review and rework), not agent runs. Three items touch health data and are people-only, because no agent workspace is approved for it.
2. Tick **Approve a PHI-safe agent workspace**. Those items move to agent drafts, 13 items fit, and the "hours saved net" figure rises. It is net: review and rework hours are already subtracted.
3. Untick it, then press **Force agent** on a health-data row. The plan is blocked and the row names the control that fails (HIPAA access and audit).
4. Tick **An engineer leaves**: the hour cap drops from 270 to 225, two fewer items fit, and a flag says the compliance-evidence work is now all agent-drafted with a single reviewer.
5. Tick **SOC 2 audit window** (alone): agents come off the two high-blast items and more people-hours are needed.
6. **Intake a request**, press **Sort it** on sample 1. A keyword baseline and the model each give initiative, data class and blast radius. If they differ, the more sensitive data class and the higher blast radius are applied, so a model cannot lower either. The page names the model and tier that answered.
7. **Board note** drafts two sentences. It is rejected if it states a number the plan did not compute, omits the bottleneck, or claims "compliant".
8. **Check the checks** shows the labelled rule cases, intake accuracy on a held-out set (separate from the set the keyword rules were written against) and the note guards run on scripted replies.

## Why it is built this way

- **Code decides, the model words.** Who does what, hours, gates and the commit list are plain functions. The model sorts text and writes one note; a failed check leaves the plain result on screen, labelled.
- **Review hours are the real cost.** An agent-drafted item costs 35% of its human time to review plus a rework share that grows as test coverage falls. Saving is reported net.
- **Compliance is a gate in the plan, not a report after it.** PHI needs an approved workspace; an agent-merged change above low blast has no independent approver; each failure names the control (SOC 2 change management, HIPAA access and audit, state cybersecurity rule on nonpublic data).
- **Coherence over speed.** When most of a team's work is agent-drafted and only one person reviews it, the plan flags it.
- **Honest labels.** The hosted free model is small; the page says which tier answered and shows a rejected reply instead of hiding it. Works with no model at all.
- **Small on purpose.** One container, no database, 192 MB.

## Run locally

```
pip install -e ".[dev]"
LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai uvicorn ahwa.api:app --port 8080
pytest -q && ruff check src tests
```

## Technical details

- Python 3.11, FastAPI, one static page, no build step. `src/ahwa/engine.py` holds the rules (`choose_mode`, `cost`, `controls`, `plan`, `coherence`, `baseline`), `draft.py` the prompts and verifiers, `gateway.py` a stdlib client for the shared gateway (`LLM_GATEWAY_URL`, retries on retryable 429, reports tier and label).
- Cost model: human `days*8`; drafted `days*8*(0.35 + 0.5*(1-coverage))`, 0.7x review for low-blast items with the reviewer-agent scenario; auto `days*8*0.1`. Mode rules are in `choose_mode`; constants in `library.py`.
- Intake merge rule: applied class and blast radius are the more cautious of the model's and the baseline's; the initiative is the baseline's when a keyword matched, else the model's.
- Eval: 12 tuned and 12 held-out request texts with labels. The keyword baseline scores per class and counts under-classified items; the held-out figures are the ones to read.
- Endpoints: `GET /health`, `/api/state`, `POST /api/plan`, `/api/intake`, `/api/board`, `GET /api/job/{id}`, `/api/check`, `/api/metrics`.
- Tests: `tests/test_engine.py` (rules, gates, eval), `tests/test_api.py` (endpoints with a faked gateway).
