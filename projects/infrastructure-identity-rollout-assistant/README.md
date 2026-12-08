# infrastructure-identity-rollout-assistant

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

![rollout screen](docs/screenshot.png)

A rollout assistant for moving a company's servers, Kubernetes clusters and databases from shared passwords and static SSH keys to short-lived certificates tied to single sign-on. You give it a customer inventory: what is running, who needs what, what the identity provider sends, and what is deployed today. It returns a phased plan with owners and sourced risks, generates the access configuration, and checks that configuration against recorded access samples. If the customer's own configuration is broken, it names the cause, shows the evidence and proposes a fix that it has already re-checked. A language model explains each result to the customer in plain words; it never decides whether something is wrong.

**Live:** https://infrastructure-identity-rollout-assistant.demo.tanglement.ai. All customers are synthetic.

## Try it in three minutes

1. The page opens on **Greenfield rollout**, a payments company on AWS with SSO over OIDC. Press **Analyze**: you get six rollout phases with owners, counts (resources, SSH nodes, roles, machine identities, static credentials to retire) and a list of risks. Each risk names its source: an inventory entry, or the sentence in the call notes that raised it.
2. Press **Generate**. The configuration appears with its roles, SSO mappings, agents and machine identities. It is marked READY only because every static check passes and all 12 recorded access samples (a person with and without an approved request, a contractor reaching production, an AI agent trying to write, an offboarded person at 9 hours) come out as expected. A hash-chained audit trail of the replay sits underneath.
3. Press **Everyone is denied** and open tab 3. The customer deployed a connector that reads the claim `groups`, while the identity provider sends `roles`. The tab shows the cause, the config line and the three failing samples that prove it, a diff, and "6 of 6 samples pass after the change". It also lists the product feedback this case would raise.
4. Press **Healthy deployment**: the deployed configuration passes everything and the assistant proposes nothing.
5. Under **More customers**, try *kubectl denied, stale access* (three faults), *Wave two stuck* and *Admin everywhere*. Under **Bring your inventory** paste your own.
6. **Eval** scores cause detection on six customers and ten fault types, with the regression gate.

## Why it is built this way

- Code decides, the model narrates. The plan, the configuration, the validation and the diagnosis are plain tested functions. The model only phrases facts the code computed, and its reply is shown only if every number in it appears in those facts. Otherwise a template is shown and the label says so.
- No configuration is "ready" unless it passes. Readiness is computed from the validator, not set by the generator.
- Every risk and every diagnosis points at evidence: an inventory entry, a configuration path, a recorded sample or a sentence from the notes.
- A fix is only proposed if it checks out. The patched configuration is re-validated: the cause must disappear and nothing new may break.
- The demo runs with no model at all. The eval and the tests never call one.

## Run it

```bash
cd projects/infrastructure-identity-rollout-assistant
pip install -e ".[dev]"
uvicorn idrollout.api:app --port 8040      # open http://127.0.0.1:8040
pytest -q
python -m idrollout.evaluate               # rewrites eval-report.md, exit 1 below the floors
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model explanations.

## Technical details

- **Input.** One YAML document per customer (`src/idrollout/customers/`): `idp` (type `oidc` or `saml`, the claim it emits, groups, whether it enforces a second factor), `policy` (maximum certificate lifetime in hours, production admin by request or standing), `resources` (SSH fleets, Kubernetes clusters, databases with environment, current auth, owner, network), `teams` and `machines` (what each group or machine identity needs, read, write or admin), free-text `notes`, recorded `samples`, and an optional `deployed` configuration. Bad input is a 422 naming the problem.
- **Plan** (`plan.py`). Six phases with counts and owners derived from the inventory. Risks come from two sources: inventory rules (static credentials, a database with no outbound path, an identity provider without a second factor, groups with no declared needs, AI agents) and keyword rules over the notes (audits, change freezes, air-gapped segments, contractors, break-glass), each quoting the sentence that matched.
- **Generated configuration.** One role per team with a maximum lifetime of 8 hours or the policy maximum if lower, a second factor on any role that reaches production, production admin marked `via: request` when the policy says so, principals per resource kind (SSH logins, Kubernetes groups, database users), one agent per resource (`relay` mode where the network has no outbound path), one-hour certificates for machine identities, and SSO mappings from each group to its role.
- **Validator** (`validate.py`). Ten static checks, one per cause: `SSO_CLAIM_MISMATCH`, `GROUP_UNMAPPED`, `K8S_PRINCIPAL_MISSING`, `TTL_OVER_POLICY`, `STANDING_PROD_ADMIN`, `MFA_OFF_PROD`, `WILDCARD_SCOPE`, `AGENT_MISSING`, `AGENT_UNREACHABLE`, `MACHINE_STATIC_CRED`. Then each recorded sample is replayed through a small access evaluator: claim lookup, group-to-role mapping, access entries, Kubernetes principal, request approval, certificate lifetime after removal, agent reachability, and replay of a static machine token. Replay is deterministic and yields a hash-chained audit trail.
- **Diagnosis** (`diagnose.py`). A cause is a static finding; failing samples are linked to it by their failure reason and shown as corroboration. A failing sample with no matching finding is reported as `UNEXPLAINED` and gets no fix. Each fix replaces the faulty path with the generated value; it is verified by applying it alone and re-validating (the cause is gone, no new cause, no new failing sample), and the full set is verified together.
- **Model path** (`llm.py`). One call per plan and per diagnosis to `{LLM_GATEWAY_URL}/v1/chat/completions`, `max_tokens` 70, visitor id forwarded; the tier and label are shown. On a gateway error, an offline tier or an ungrounded reply the template is used. Identical guided requests are served from the gateway cache.
- **State.** None. Every request recomputes from the inventory; uploads are capped at 200 KB and the UI renders all text with `textContent`.
- **Eval** (`evaluate.py`, report in `eval-report.md`): six customers, ten causes (each appears in at least one key), two no-action controls. Precision, recall and F1 per cause; fix verification; the share of failing samples that a diagnosis cites; the generated configuration passing all recorded samples; every risk source resolving to a real inventory entry or note sentence. The tests also break an answer key and give a control a fault on purpose to prove the eval fails.
- **Limits.** The access evaluator models roles, mappings and certificate lifetimes; it does not talk to a real identity provider, cluster or host. The configuration format is a neutral YAML written for this demo.
- **Grounding limit.** The check compares the numbers in a reply with the numbers in the facts. It cannot tell that a number was attached to the wrong noun, so a small model can still phrase something loosely; the label names the model that wrote it, and the structured result next to it is always the code's.
