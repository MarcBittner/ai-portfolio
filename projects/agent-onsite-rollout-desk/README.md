# agent-onsite-rollout-desk

**Install an AI agent into a customer's environment, wire it to their systems, and fix what breaks.**

Live: https://agent-onsite-rollout-desk.demo.tanglement.ai

![A failed run, its diagnosis and the customer update](docs/screenshot.png)

Getting an agent working on a laptop is the easy part. At a customer it has to accept their sign-in
tokens, stay inside their network rules, and talk to their CRM, warehouse and ticket system. This demo
is that last mile, small enough to see all of it. Customers and data are fictional.

## Try it (about three minutes)

1. Pick an environment (cloud, on-premises or hybrid) and press **Install and run**. The agent finds
   why an order is late and drafts a ticket. Every hop is listed with its layer.
2. Pick something to break, such as "IdP renamed the groups claim", and press **Break it and run**.
3. Read the diagnosis, the span it rests on and the drafted customer update, then press
   **Apply fix and rerun**.
4. Break the ticket system. No rule covers it, so the desk says it does not know and asks for an
   escalation.
5. Open the manifest and integration guide it produced, and run the regression gate.

## Why it is built this way

- **Code decides.** The model proposes the next step; a proposal that does not match the workflow is
  rejected and shown. Its customer update is dropped for a template if it adds a number or claims
  the problem is solved. Permissions come from the verified token, never from the model.
- **Every failure has a layer.** Identity, network, integration, orchestration or model input, so the
  right team gets the ticket.
- **Not knowing is an answer.** An unrecognised failure is escalated, not guessed at.
- **Honest labels.** The page names which model answered, or says that none did.

## Run it

    pip install -e '.[dev]'
    uvicorn rollout.api:app --reload
    pytest -q
    python -m rollout.evaluate

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to turn the model on.

## Technical details

| Part | File |
|---|---|
| Signed tokens, key ids, audience and expiry checks, group-to-scope mapping | `src/rollout/identity.py` |
| Environments, mock systems, eight injectable faults | `src/rollout/sites.py` |
| Agent loop, tool scopes, trace spans | `src/rollout/agent.py` |
| Diagnosis rules, checked customer update, fixes | `src/rollout/doctor.py` |
| Manifest (Compose or Kubernetes) and integration guide | `src/rollout/handoff.py` |
| Gate: 3 environments x 8 faults | `src/rollout/evaluate.py` |

The server keeps no state: each request carries the environment, the faults and the fixes.

Limits: the identity provider and business systems are simulated in process (HMAC tokens, not a real
OIDC server). Every environment calls the same shared model, including the "on-premises" one.
The manifests are illustrative and are not applied to a cluster. The gate tests rules
written for these faults, so it catches regressions and says nothing about unseen outages.
