# member-care-action-desk

Health plans want AI that gets a member to actually do something: refill, book a visit, talk to a pharmacist. The hard part is not writing the message. It is making sure the agent is right about the member, allowed to act, and still safe after the next change. This demo shows that.

**Live:** https://member-care-action-desk.demo.tanglement.ai · everything is invented, and no message is ever sent.

## Try it (about 3 minutes)

1. Press **Run agent**. Two care gaps appear, each with its evidence, the plan policy it rests on, a drafted message and the checks it passed. Approve one and watch the audit log.
2. Pick **No consent on file**, or set the hour to 22. The actions are blocked and say why.
3. Pick **Bad data**. The record fails validation and nothing is proposed.
4. Switch to the second plan. Different adherence bar, channels, tools and approval rules; same code.
5. Under **Release gate**, try a change request. Both are blocked because a safety class drops.

## Why it is built this way

- **Code decides, the model writes.** Whether a gap exists and whether an action is allowed are tested functions. A draft that names a medicine or a condition is thrown away and the screen says so.
- **A new client is configuration.** Thresholds, channels, hours, tools and policies are per plan. Another plan's members and policies cannot be reached.
- **People approve actions** unless the plan has explicitly allowed one to run on its own.
- **Changes are gated by evals**, scored per class so a safety regression cannot hide inside an average.
- **Every run is traceable**, with counts of what was reviewed, blocked and replaced.

## Run it

```bash
./run.sh setup && ./run.sh test && ./run.sh eval
./run.sh serve   # http://127.0.0.1:8093
```

## Technical details

- Python 3.11, FastAPI, one static page. State is in memory.
- `fhir.py` validates the subset of FHIR R4 the desk reads (Patient, Condition, MedicationDispense, Encounter, Observation).
- `gaps.py` computes proportion of days covered, overdue A1c and screening, and missed emergency follow-up. These are simplified and are not certified quality measures.
- `retrieval.py` is BM25 over one plan's passages only. `controls.py` holds the action checks. `agent.py` orchestrates and traces.
- The model is reached through the shared [llm-gateway](../llm-gateway) (`LLM_GATEWAY_URL`). Without it, or on a rate limit, a template is used and labelled. Only the first action of a run calls the model, to keep a small CPU model responsive.
- The member's first name goes into the prompt. A real deployment would substitute it after generation and run under a business associate agreement.
- Not included: authentication, a database, real FHIR server or messaging integrations, X12/EDI. The plan selector stands in for a signed-in tenant.
