# Service certificate rotation desk

Find the service certificates that are about to cause an outage, plan the rotation as a Git change, and prove each one with a real TLS handshake before it is applied.

**Live demo:** https://service-cert-rotation-desk.demo.tanglement.ai

![The rotation desk](docs/screenshot.png)

## What it shows

A made-up estate of twelve internal services on mutual TLS. Their certificates are real ones, generated when you open the page, with problems planted in them: one expired, one revoked but still deployed, several about to expire, a weak key, lifetimes too long for the class of data handled, and an issuing CA that will expire before the certificates it signed.

## Try it (about three minutes)

1. Read the ranked list. Expired and revoked certificates on sensitive data come first.
2. `entity-graph` is selected. Press **Approve and rotate**. The canary handshake fails, because clients do not trust the new CA yet, and nothing changes.
3. Press **Publish trust bundle**, then **Approve and rotate** again. A new short-lived certificate is issued, verified, switched in, and the old serial is revoked.
4. In **On call**, the pre-filled log line blames an expired certificate. Press **Diagnose**: the evidence rejects that cause.
5. Press **Run checks** to see the per-class results.

## Why it is built this way

- **Trust before certificates.** Rotating a server onto a new CA before clients trust it is how a rotation becomes an outage, so the order is enforced by a handshake, not by a runbook.
- **Code decides, the model suggests.** A model proposes the cause of a TLS error. It is accepted only when the certificate, the revocation list and a handshake agree.
- **A person approves.** No rotation runs without a named approver, and each one is logged.
- **Data class sets the lifetime.** Services handling restricted data get 30-day certificates; the policy table drives both the findings and the planned change.

## Technical details

Python 3.11, FastAPI, `cryptography`, one static page.

| Part | File |
|---|---|
| Root and issuing CAs, leaf certificates, revocation lists, in-memory TLS handshake | `src/certdesk/pki.py` |
| The synthetic estate and lifetime policy | `src/certdesk/estate.py` |
| Findings and ranking | `src/certdesk/scan.py` |
| cert-manager manifest diff, rotation waves, canary and apply | `src/certdesk/rotate.py` |
| TLS error triage and the evidence guard on model output | `src/certdesk/diagnose.py` |
| Per-class checks | `src/certdesk/evaluate.py` |

Run it:

```bash
pip install -e '.[dev]'
pytest -q
python -m certdesk.evaluate
uvicorn certdesk.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to use a model. Without it, triage uses text rules and the page says so.

**Limits.** Keys live in process memory and each browser tab gets its own estate. The manifest diff is shown but not committed to a repository or applied to a cluster. Revocation is checked for the leaf certificate only. The checks run on cases written alongside the rules, so they catch regressions and do not measure detection quality.
