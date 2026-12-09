# specialty-surgical-intake-agent-desk

An AI intake agent for a specialty surgery practice, with a nurse or surgeon in the loop and an evaluation gate in front of every release. The agent reads a patient's message (a new injury, recovery after a joint replacement, a question about pain medicine), calls tools, and proposes where the patient should go: self care, a routine visit, a same-day visit or urgent escalation. A reviewer approves or edits it, and an edited case can be added to the evaluation set. Four agent versions are scored against surgeon-and-nurse labels, and a version is only promoted if it passes a safety gate.

**Live:** https://specialty-surgical-intake-agent-desk.demo.tanglement.ai

All patients are invented. Nothing here is medical advice.

## Try this (about 3 minutes)

1. Pick **c01** (chest pain and breathlessness four days after a knee replacement) and press **Run agent**. The tool trace shows the red-flag screen naming a possible blood clot in the lung, and the disposition is urgent.
2. Press **Ask live model**. The shared free model answers; the page says which one. If the model answers lower than the safety tools allow, code raises it and says so.
3. Pick **c09** (a patient on the blood thinner apixaban took ibuprofen after a hip replacement) with version **v2-red-flag-screen**: the agent misses the interaction. Switch to **v3-flags-and-meds**: the medication tool catches it.
4. Try **c03** (numbness between the legs and a bladder accident) and **c08** (a leg that looks shorter after a hip replacement): both are urgent from the screen alone.
5. Under "Clinician review" press **Edit**, pick another disposition, tick "add to eval set" and save. The case joins the evaluation table below.
6. In the evaluation table press **Check gate** on **v1-guideline-only** (blocked: it under-triages all eight dangerous cases) and on **v0-escalate-all** (blocked: it sends two thirds of patients to urgent care). Then look at **c22**: even v3 misses a child's injured forearm, and the table says so.

## Why this fits an AI-native specialty-care practice

A practice that puts an AI workforce in front of patients needs four things the page shows in miniature:

- **Guardrails the model cannot override.** The red-flag screen (post-operative clots, wound infection, cauda equina, a cast that cuts off circulation, an open fracture, a septic joint, a limb out of place, a dislocated implant) and the blood-thinner, opioid and SSRI checks are plain code. A model can raise a disposition or explain it, never lower it.
- **Evals that gate every release.** Under-triage is counted on its own and one missed dangerous case blocks a version, whatever its average. Over-triage has a cap, because it costs clinic staff time.
- **A human in the loop who improves the system.** A reviewer's edit is recorded as a disagreement and can become a permanent evaluation case.
- **Honest labels.** Every result says whether rules alone or a model plus rules answered, and names the model tier.

The data is shaped like an orthopedic practice's inbox, so the same pattern carries to other specialties by swapping the guidelines, flags and interactions.

## Run locally

```
./run.sh setup && ./run.sh serve        # http://127.0.0.1:8048
./run.sh test
python -m surgical_intake.cli eval          # offline scores, same numbers as the page
python -m surgical_intake.cli gate v1-guideline-only   # exits 1 when blocked
```

Set `LLM_GATEWAY_URL` to use a model; without it the page works on rules only.

## Technical details

- Python 3.11, FastAPI, a single static page, no database (reviews are kept in memory and reset on restart).
- `tools.py`: `find_guideline` (9 guidelines), `red_flag_screen` (8 patterns), `medication_check` (4 interaction rules). Each returns a floor.
- `agent.py`: the fixed tool loop per version, then an optional model step with a 60-token JSON reply. The final disposition is `max(model, floor)`.
- `evals.py`: 24 synthetic cases in four slices (red flag, medications, routine, ambiguous) labelled by a surgeon and nurse panel. The report is deterministic and carries a digest. The gate checks the red-flag slice, total under-triage, the over-triage cap (35%) and an accuracy drop limit (2 points).
- Known gap the eval shows: v3 still under-triages a child with a bent forearm after a scooter fall (c22).
- Adapted from `clinical-intake-agent-review-desk` with orthopedic cases, flags and interactions.
- Container: `Dockerfile` listens on `$PORT`, `GET /health`, 192 MB.
