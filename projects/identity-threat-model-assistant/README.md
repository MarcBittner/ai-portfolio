# Identity threat-model assistant

Takes the design of an identity or privileged access feature and drafts its threat model: which threats apply, which ones the design leaves open (with the sentence that raised each), and the mitigation for each. Every open threat is then tracked from ticket to evidence, and the release stays blocked until the high-severity ones are verified or the risk is accepted in writing.

Live demo: https://identity-threat-model-assistant.demo.tanglement.ai

Everything is synthetic. The sample designs cover AI agent access, just-in-time elevation, session recording, SAML sign-on, break-glass, a secrets API, offboarding and push approval.

## Why this fits product security for an identity platform

- **Design review as part of the release.** The threat model is not a document that gets filed; it is a gate with an owner and evidence per item.
- **AI that widens coverage without being trusted.** The model may suggest one more threat. Code keeps it only if it quotes the design and is not already listed.
- **Findings become pipeline checks.** Each threat names the test that keeps it fixed, and unfinished items export as defect-tracker tickets.

## Try it (about 3 minutes)

1. Press **Threat model: AI agent asks for production access**. The gate says BLOCK: the grant never expires, the approver can be the requester, the agent holds a static password.
2. On a red threat, type a ticket and owner and press **Plan**, then type the evidence and press **Verify**. A blank note is refused.
3. Press **Make tickets** for the unfinished items, and **Ask the model for one more threat**. The page names the model tier that answered, or says the suggestion was rejected.
4. Pick **Just-in-time admin elevation (well designed)**. Each threat quotes the control that covers it and the gate says SHIP.

## How good are the rules?

Six designs were used while writing the rules and score 100% precision and recall, which only shows nothing has regressed. Four more were held out and never tuned on: they score 100% recall and 71% precision (two false alarms). The sets are small. Rules match phrases, so a control described in unusual words shows up as a false gap, and a reviewer still reads the design.

## Run it

```
pip install -e ".[dev]"
uvicorn itma.api:app --port 8080       # http://localhost:8080
python -m itma.evaluation              # exit 1 if the eval drops below its floor
pytest -q
```

Set `LLM_GATEWAY_URL` to enable the model suggestion.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, no database. Threat models are held in memory and reset on restart.
- **Threat library:** `src/itma/data/threats.json`, 12 identity threats with STRIDE category, severity, trigger patterns, control patterns, mitigation and pipeline check. Matching is per sentence, so evidence is always a quotable sentence.
- **Tracking:** open, planned, verified, accepted. Every state other than open needs a note.
- **Gate:** BLOCK while any high-severity threat is open or planned, or any other threat is open; SHIP WITH ACCEPTED RISK if anything was accepted; otherwise SHIP.
- **Model path:** one call through a shared gateway with a 110-token cap. The answer must be a threat plus a quote that appears in the design.
- **Deploy:** Dockerfile, `$PORT`, `GET /health`, 256 MB.
