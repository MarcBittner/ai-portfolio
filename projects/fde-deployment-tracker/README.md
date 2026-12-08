# fde-deployment-tracker

A workbench for the engineer who takes an AI product into a customer's environment. Feed it the customer's call notes and a few recorded sample events; it writes the deployment plan with owners and sourced risks, generates the intake configuration and checks it against the recordings, flags what has drifted, diagnoses failing deliveries, and turns what repeats across customers into a playbook.

**Live:** not deployed yet. Run it locally (below). Three fictional customers; nothing here is real data.

## Try this (about 3 minutes)

1. Press **1. Alder: a clean rollout**. The notes become tasks with owners and due dates, and risks that quote the sentence they came from. The generated configuration is marked READY only after every check passed against the recorded samples.
2. Press **2. Cinder: deliveries are failing**. The configuration is BLOCKED, never marked ready, because 8 of 20 recorded deliveries were rejected. The diagnosis names the cause (a signing secret rotated), quotes the log lines, links the call note that explains it, and proposes the fix.
3. Press **3. Brightwave: what has drifted?** Compare what was agreed with what is deployed: an overdue commitment, a region that contradicts the data rules, a field that should be masked, and a requirement raised after kickoff.
4. Press **4. Playbooks across customers**. Topics that came up with two or more customers become checklists; each customer also gets the questions it has not been asked yet.
5. Press **5. Show the eval**: per-topic numbers, the cases it gets wrong, and the gate.
6. Paste your own log lines into step 4. Unknown failures get "inconclusive", not a guess.

Tick the optional box to let a free hosted model read the notes and word the diagnosis. The page says which model answered and says so when its answer was rejected.

## Why it is built this way

- **The code decides; the model proposes.** Ready, risk and cause come from tested rules. A model-proposed item is kept only if its quote appears word for word in the notes; its wording is kept only if it names the cause the rules found.
- **Everything shown has a source:** a note id, a sentence, or a log line number.
- **Nothing is ready without a validator pass.** A blocked configuration is not offered as an artefact.
- **Works offline.** No key is needed.

## Run locally

```bash
cd projects/fde-deployment-tracker
./run.sh setup
./run.sh serve     # http://127.0.0.1:8022
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; static page, no build step. In-memory data, no database. Container: `Dockerfile`, serves on `$PORT`, `GET /health`.
- `extract.py`: sentence-level signatures for ten topics (SSO, data residency, personal data, IP allowlist, rate limit, legacy format, security review, handover, secret rotation, uptime target); kind (blocker, commitment, requirement, context) and owner from wording and who spoke; due dates parsed. `propose_with_model` accepts model items only when `quote` is a sentence of the cited note and the tag is known.
- `plan.py`: tasks and risks with sources; severity from kind and topic.
- `integrate.py`: discovers the field mapping from recorded payloads of three different shapes, builds the configuration (region from the residency note, auth from the SSO note, masking from the personal-data note), and validates mapping coverage, timestamps, region, auth, masking, allowlist and the recorded delivery success rate (95% needed).
- `diagnose.py`: regex signatures over delivery logs (expired certificate, rotated secret, region mismatch, schema change, IP block, rate limit, upstream timeout) with a fixed priority; correlates the first failure with a call note on the related topic.
- `drift.py`: scope added since the kickoff baseline, commitments past due and not done, deployed region/masking/auth against what the notes imply. `playbook.py`: topics seen with at least two customers, and per-customer unasked questions.
- `llm.py`: client for the shared free gateway (`LLM_GATEWAY_URL`); fallback or offline tiers are labelled.
- `evaluate.py`: 25 labelled sentences, 14 labelled logs, 13 validator cases (including mutated configurations that must stay blocked), playbook and grounding checks. Gate: extraction F1 at least 0.9, diagnosis accuracy at least 0.85, no configuration wrongly marked ready, every item grounded and every risk sourced. Cases are written alongside the rules, so this is a regression guard, not a benchmark; known misses (a paraphrased blocker, a rotation that surfaces as "token expired") are listed.
- Limits: signatures are regex, not semantic understanding; the extra model pass can add items but never remove or overrule a rule.
