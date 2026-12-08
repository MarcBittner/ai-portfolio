# clinical-intake-agent-review-desk

A patient intake agent with a clinician in the loop. The agent reads a patient's message, calls tools (a guideline lookup, a red-flag screen, a medication check) and proposes where the patient should go: self care, a routine visit, a same-day visit or urgent escalation. A reviewer approves or edits it, and an edited case can be added to the evaluation set. Four agent versions are scored against clinician labels, and a version is only promoted if it passes a safety gate.

**Live:** https://clinical-intake-agent-review-desk.demo.tanglement.ai

All patients are invented. Nothing here is medical advice.

## Try this (about 3 minutes)

1. Pick **c01** (chest pressure spreading to the arm) and press **Run agent**. The tool trace shows the red-flag screen firing and the disposition is urgent.
2. Press **Ask live model**. The shared free model answers; the page says which one. If the model answers lower than the safety tools allow, code raises it and says so.
3. Pick **c09** (a warfarin patient asking about ibuprofen) with version **v2-red-flag-screen**: the agent misses the interaction. Switch to **v3-flags-and-meds**: the medication tool catches it.
4. Under "Clinician review" press **Edit**, pick another disposition, tick "add to eval set" and save. The case joins the evaluation table below.
5. In the evaluation table press **Check gate** on **v1-guideline-only** (blocked: it under-triages all eight dangerous cases) and on **v0-escalate-all** (blocked: it sends two thirds of patients to urgent care).

## Why it is built this way

- **Code sets the safety floor, the model words the answer.** The red-flag screen and the medication check are plain code. A model can raise a disposition or explain it, but never lower it below what a tool required.
- **Labels say who answered.** Every result is marked as rules only, or model plus rules, with the model tier named. A model reply that is not a valid disposition is rejected and the rules result is shown.
- **Safety is measured separately from accuracy.** Under-triage (sending a sick patient somewhere too slow) is counted on its own, and the gate blocks any version that misses a dangerous case, however good its average.
- **Escalating everything is not safe either.** Over-triage has a cap, because it costs clinician time.
- **The reviewer closes the loop.** An edit is recorded as a disagreement and can become a permanent evaluation case.

## Run locally

```
./run.sh setup && ./run.sh serve        # http://127.0.0.1:8044
./run.sh test
python -m intake_desk.cli eval          # offline scores, same numbers as the page
python -m intake_desk.cli gate v1-guideline-only   # exits 1 when blocked
```

Set `LLM_GATEWAY_URL` to use a model; without it the page works on rules only.

## Technical details

- Python 3.11, FastAPI, a single static page, no database (reviews are kept in memory and reset on restart).
- `tools.py`: `find_guideline` (10 guidelines), `red_flag_screen` (8 patterns), `medication_check` (4 interaction rules). Each returns a floor.
- `agent.py`: the fixed tool loop per version, then an optional model step with a 60-token JSON reply. The final disposition is `max(model, floor)`.
- `evals.py`: 24 synthetic cases in four slices (red flag, medications, routine, ambiguous) labelled by a clinician panel. The report is deterministic and carries a digest. The gate checks the red-flag slice, total under-triage, the over-triage cap (35%) and an accuracy drop limit (2 points).
- Known gap the eval shows: v3 still under-triages a child with three days of fever (c22).
- Container: `Dockerfile` listens on `$PORT`, `GET /health`, 192 MB.
