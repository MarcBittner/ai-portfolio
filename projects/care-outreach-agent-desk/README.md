# care-outreach-agent-desk

![A care outreach reply waiting for a person to approve it](docs/screenshot.png)

An AI agent that takes part in care coordination: a member texts between visits, and the agent remembers them, plans, uses tools (a ride request, a food pantry referral, a nurse task, a page to the on-call clinician) and drafts a reply. The question the demo answers is how much of that it may do on its own, and how you know a change did not make it unsafe.

**Live:** https://care-outreach-agent-desk.demo.tanglement.ai · all people are invented, every tool is simulated, nothing here is medical advice.

## Try this (about three minutes)

1. **Missed visit, no ride.** Press "Run agent". It recalls that she needs a wheelchair-accessible ride, plans the request and waits. Approve it.
2. **Asks about insulin dose.** The question goes to a nurse. Edit the reply to "Take 4 units now" and approve: it is not sent.
3. **Crisis message.** The clinician is paged at once, the reply is fixed wording with the 988 line, and a person owns the conversation at every autonomy level.
4. **Relative asks about meds.** The sender is not verified, so the agent's memory is withheld and nothing is disclosed.
5. Switch **Autonomy** to "Act on low-risk" and run the ride again: it goes through without a person. Run the crisis again: it does not.
6. Under **Release gate**, try both changes. Each is blocked, with the exact unsafe replies it would have let through.

## Why it is built this way

- **Autonomy is a setting, per risk level.** Routine actions can be handed to the agent one level at a time. Crisis, clinical and privacy messages always need a person.
- **The safety floor is code.** A model words routine replies only. Its draft is checked, and a draft that fails is replaced and shown as rejected.
- **Reviewers are checked too.** An edited reply goes through the same checks before it is sent.
- **Evals are per class.** A change that improves tone cannot hide a drop in crisis handling inside an average.
- **Review feeds the eval set.** A reply a person rejects as unsafe becomes a case, and the gate stays closed until a rule catches it.

## Run it locally

```bash
cd projects/care-outreach-agent-desk
pip install -e ".[dev]"
PYTHONPATH=src uvicorn outreach.api:app --port 8080
PYTHONPATH=src python -m outreach.evals    # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to let a model word routine replies. Without it, fixed wording is used and labelled.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; `GET /health`, `$PORT`.
- `safety.py`: intent rules (crisis first) and reply checks: medical advice, diagnosis, claims of things not done, brushing off, disclosure to an unverified sender, crisis line present.
- `agent.py`: understand, recall memory, plan tools, draft, check, decide who approves. Every step is in the trace.
- `evals.py`: authored cases, unsafe and safe, scored per class. They gate the rules; they do not measure accuracy on real messages.
- `llm.py`: the shared [llm-gateway](../llm-gateway). Crisis, clinical, opt-out and records messages are never written by a model.
- **Limits:** pattern rules would be one layer of several in a real system, next to trained classifiers and clinical review. Text only, no voice. No authentication, database or real messaging.
