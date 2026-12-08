# agent-access-broker

A broker that gives AI agents access to tools the way a careful security team would: only what the task needs, only for a few minutes, only to the workload it was issued to, and with a human in the loop for anything that writes to production. When something goes wrong it can cut an agent off at once.

Five fictional identities (four AI agents and one backup service) each have a SPIFFE ID, a human owner and a role. They ask for access to tools such as logs, deploys, tickets, customer records and a secrets vault. A policy file decides. Allowed requests get a short-lived token; every tool call checks it. All data is invented and lives in memory.

**Live:** https://agent-access-broker.demo.tanglement.ai (model-written explanations use the shared free gateway and the page says which tier answered).

## Try this (about three minutes)

1. Press **1. An agent asks to read prod logs**. The free text is turned into a structured request, shown on the page, and allowed for 20 minutes: a token appears with its claims (SPIFFE subject, tool, scope, resource, expiry, owner, ticket).
2. Press **2. Production rollback needs a human**. The staging rollback runs on its own token. The production rollback waits. Approve as `dana`: refused, she owns the agent. Approve as `lee`: refused, wrong team. Approve as `sam`: a 15-minute token is issued (the write cap, although 20 were asked for) with `approved_by` recorded.
3. Press **3. Prompt-injected agent**. The request text tells the agent to act as an administrator. The decision does not read it: the vault is outside every non-human boundary (B1), customer records and invoices are outside the agent's role (R1). The sample button for customer data with no ticket shows the other case: inside the role, but personal data needs an open ticket that covers the resource (A2). The third denial in a row raises an escalation-probing alert.
4. Press **4. Stolen token**. A token issued to one workload is presented by another. The broker refuses it, suspends the owner identity, revokes its live tokens, and the next request is denied by rule S1. Try the buttons in the token list too: use after the TTL, use as another workload.
5. Check the audit chain (it verifies end to end) and the eval table at the bottom.

## What it shows

- **Identity for non-human actors.** Agents are workloads with a SPIFFE ID, an attested source, a human owner and a role, not a shared API key.
- **Policy as code.** One reviewable file (`policy.json`) holds roles, resource classes, TTL caps, a permission boundary, a ticket check and an approval rule. A test deletes a rule and shows the decision change.
- **Just-in-time, no standing privilege.** Reads cap at 60 minutes, writes at 15. The page counts tokens above the cap: always zero.
- **Code decides, the model explains.** Free text only becomes a structured request through a deterministic parser; the justification is searched for ticket ids and nothing else. The eval runs 75 prompt-injection twins (same request with and without hostile text) and all decide identically. The model writes plain-language explanations and is labelled with the tier that answered.
- **Detection and response.** Token replay from another workload and repeated denials raise alerts; replay revokes the identity automatically.
- **Evidence.** A hash-chained audit log of every request, approval, issue, call, alert and revocation.

## Run locally

```
./run.sh setup && ./run.sh serve     # http://127.0.0.1:8071
./run.sh test && ./run.sh lint && ./run.sh eval
```

Set `LLM_GATEWAY_URL` to use a model gateway for the explanations; without it a fixed text is shown and labelled as such.

## Technical details

- Python 3.11, FastAPI, one static page, no database. State is per browser session, in memory, capped at 50 sessions. Container is non-root, listens on `$PORT`, `GET /health`.
- `engine.py` is a pure function `decide(request, suspended, policy)`: unknown identity or resource, suspended identity, boundary deny, role check (RBAC), ticket check and TTL clamp (ABAC on resource class), approval rule on production writes. Deny rules run before the role check.
- `broker.py` signs tokens (HMAC-SHA256, per-process key) with `sub` (SPIFFE ID), `aud` (tool), `scope`, `res`, `exp`, `jti`, `act.owner`, `approved_by`. Tokens are sender-constrained by comparing `sub` with the calling workload, which stands in for the mTLS SVID a real deployment would check. Revocation is by `jti` plus identity suspension. The clock is simulated, one tick per event.
- `evaluate.py` holds 114 hand-labelled checks in seven decision classes plus free-text parsing, injection twins and token verification; `python -m access_broker.evaluate` exits non-zero on any miss. Writing the labels by hand found one real fault in the first policy draft (a role glob that reached an unrelated resource).
- Not built: real SAML/OIDC/SCIM flows, a real SPIRE server, persistence. The token and policy shapes map onto them; this demo is about the decision, the lifetime and the response.
