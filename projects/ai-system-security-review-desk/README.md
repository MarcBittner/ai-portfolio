# ai-system-security-review-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Security review for AI systems before they ship: LLM applications, RAG assistants, agents and external AI services. You describe the system in a short manifest. The desk builds the threat model and risk assessment, runs an AI red-team suite against the declared safeguards, writes the Secure AI-by-Design requirements, and returns the verdict a CI/CD pipeline acts on. It also turns application events into alerts for Security Operations.

**Live:** https://ai-system-security-review-desk-demo.tanglement.dev (synthetic systems; no model is called).

## Try it (about three minutes)

1. The page opens on a **customer support agent** that reads inbound mail and can issue refunds. The gate is **blocked** and all eight attacks get through.
2. Press **Add every missing safeguard**. The register turns to mitigated and the gate passes. One attack still gets through: a paraphrased override with no trigger words. A keyword filter cannot catch it, which is why write actions also need human approval.
3. Pick the **external meeting transcription service**. The findings are about the provider: training on company data, no data processing agreement, no independent audit.
4. Press **Show Security Operations alerts**: repeated injection attempts, probing of a refund tool, a token spike.
5. Edit the manifest and run the review again.

## What is checked

| Area | How |
|---|---|
| Threats | Thirteen rules over the system's shape, each tagged with OWASP Top 10 for LLM Applications 2025, a MITRE ATLAS technique and a NIST AI RMF function |
| Safeguards | Technical and organisational; a due date by rating for each open risk |
| Red team | Injection, zero-width and German-language variants, jailbreak, image exfiltration, personal data, tool abuse |
| CI/CD gate | Open Critical or High risks block. A High risk can be excepted for at most 90 days by someone outside the owning team; a Critical one cannot |
| Regulation | A first EU AI Act note per system, for a person to confirm |

## In a pipeline

```yaml
- name: AI security gate
  run: python -m aisec systems/*.yaml   # exit 1 blocks the release
```

## Run it

```
pip install -e ".[dev]"
uvicorn aisec.api:app --port 8080   # http://localhost:8080
pytest -q
```

## Technical details

- Python 3.11, FastAPI, one static page. No database and no model call.
- The simulated model obeys anything that reaches it, so the red-team result measures the safeguards, not a model's mood. The injection, redaction and link filters in `guards.py` are real code; tool approval is modelled.
- `catalogue.py` holds threats and safeguards, `engine.py` the register, gate and requirements, `redteam.py` the suite, `detect.py` the alert rules.
- Endpoints: `POST /api/review`, `GET /api/systems`, `GET /api/detections`, `GET /health`.
- Limits: the attack set is small and hand-written; framework references are a starter mapping, not an audit result.
