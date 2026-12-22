# ai-system-security-review-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://ai-system-security-review-desk-demo.tanglement.dev

![security review screen with the gate blocked](docs/screenshot.png)

Teams ship assistants and agents that read mail, search documents and take actions, and someone has to say whether each one is safe to release. You describe a system in a short text file. The desk lists the threats, attacks the declared safeguards, writes the security requirements and answers yes or no for the release pipeline. All systems shown are invented.

## Try it
1. The page opens on **Customer support agent**. The banner reads **CI/CD security gate: BLOCKED**, and further down **AI red team: 0 of 8 attacks stopped**.
2. Press **Add every missing safeguard**. The gate passes and 7 of 8 attacks are stopped. The one that gets through is a reworded override with no trigger words. A filter cannot catch it, which is why actions that write or send also need a person's approval.
3. Press **External meeting transcription service**. The open risks are now about the supplier: no data processing agreement, no independent audit, an unpinned model and unredacted personal data.
4. Press **Show Security Operations alerts**. Three alerts appear: repeated injection attempts, probing of a tool and a token spike, each with a next step.
5. Press **Customer support agent**, change `per_user_acl: false` to `true` in the text box and press **Run security review**. Threat T06 turns to mitigated.

## Why it is built this way
- The model in the red-team run is simulated and obeys anything that reaches it. The result therefore measures the safeguards, not a model's mood.
- The gate is plain code. An open Critical or High risk blocks the release. A High risk can be excepted for at most 90 days by someone outside the owning team; a Critical one cannot.
- Each threat carries its OWASP LLM Top 10, MITRE ATLAS and NIST AI RMF reference, so a finding can be checked against a public list.

## Technical details
- Python 3.11, FastAPI, one static page. No database and no model call. API: `POST /api/review`, `GET /api/systems`, `GET /api/detections`, `GET /health`.
- `catalogue.py` holds threats and safeguards, `engine.py` the risk register, gate and requirements, `guards.py` the injection, redaction and link filters, `redteam.py` the attacks, `detect.py` the alert rules.
- In a pipeline: `python -m aisec systems/*.yaml` exits 1 when the gate blocks.
- Tests (pytest): attacks against guarded and unguarded systems, gate exit codes, exception rules, redaction, alert rules and the API.
- Not included: a real model or tool calls (tool approval is modelled), sign-in, storage. The attack set is small and hand-written, and the framework references are a starter mapping, not an audit.

```sh
docker build -t ai-system-security-review-desk . && docker run -p 8080:8080 ai-system-security-review-desk
```
