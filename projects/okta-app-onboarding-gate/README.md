# okta-app-onboarding-gate

Built for a security engineer who owns application onboarding and identity integration: Okta (SAML and OIDC apps, provisioning, factor policy), Azure and AWS workload identity, Kubernetes, CI/CD policy checks and Splunk detections, all in Python. This is a variant of idp-tenant-governance-desk with a new first tab, **App onboarding**.

## Why this fits an identity and DevSecOps role

- An app request is checked by written rules: SAML signing, audience and ACS URLs; OIDC exact redirects, no implicit flow, PKCE for public clients; a named owner; SCIM or a written exemption; phishing-resistant factors on the restricted tier; federated or managed cloud workload identity instead of static keys; secrets under 90 days; a Kubernetes service account bound by OIDC federation; a CI check on the app definition.
- Each request yields a verdict (approve, changes, block), the Okta app config, the Terraform for it and a Splunk alert for failed-SSO bursts. Nothing is sent anywhere.
- Try the three requests: a payroll portal that passes, a data notebook that is blocked (implicit flow, wildcard and http redirects, no owner, SMS, static AWS key), and a Kubernetes batch runner blocked for a 211-day Azure client secret.
- `onboard.py` holds the rules; `POST /api/onboard {"sample": "batch"}` runs them. The drift, lifecycle, change-gate and token-debugger tabs below are unchanged.

A desk for the person who owns a company's workforce sign-in system. It looks at a synthetic tenant and does four jobs: finds where the live configuration has drifted from the baseline kept as code, turns HR events into the provisioning operations that should follow, tells you who would be locked out before a policy change goes live, and explains why a SAML or OIDC login fails. A language model writes the change tickets; code checks every number and name in them.

**Live:** https://okta-app-onboarding-gate.demo.tanglement.ai (synthetic tenant only; nothing real is read or changed; the model uses the shared free gateway and the page labels which tier answered).

## Try this (about three minutes)

1. **Drift.** Press "Check the tenant against the baseline". Eight findings: an admin policy that stopped requiring managed devices, SMS allowed again, a 72-hour session, an app with no owner and no provisioning, an API token that never expires, and an AI agent holding a scope it should not have. The wiki and the admin console have no provisioning on purpose; they are not flagged.
2. Press **Write ticket** on the agent finding. The model drafts a two-sentence ticket; the page shows whether code accepted it.
3. **Lifecycle.** Press "Reconcile". A leaver still active nine days after leaving, a mover who kept old access, a joiner without an account, and an account with no HR record. Each has its SCIM operation.
4. **Change gate.** Simulate "WebAuthn only": 7 of 15 accounts locked out, so it is staged with a rollout plan. Simulate "push only": the break-glass accounts would be locked out, so it is blocked.
5. **Token debugger.** Pick "issuer with a trailing slash", then "invalid audience after an app clone". The failing check, the cause and the fix are shown.
6. **Eval.** The numbers, and what a plain field-by-field diff scores on the same cases.

## Why it is built this way

Identity changes fail in two ways: nobody notices a slow drift, or one policy change locks everyone out. So the verdicts come from small tested functions, and the model never decides. It phrases tickets from facts the code hands it, and a checker rejects any text that states a number or a name that is not in those facts.

## Technical details

- Python 3.11, FastAPI, one static page, no database. State is rebuilt on start. One container, 256 MB.
- `tenant.py`: synthetic HR records, IdP accounts, baseline and live configuration shaped like an Okta tenant (sign-on policies, apps, API tokens, OAuth grants).
- `drift.py`: six classes (policy weakened, session too long, no owner, provisioning gap, unbounded credential, agent over-scoped). Exemptions come from the baseline, not from the code.
- `lifecycle.py`: department rules give desired access; the diff against the IdP becomes `create`, `patch`, `deactivate` or `suspend` operations with an SLA flag.
- `blast.py`: runs a proposed policy against every active account; more than 10% affected means stage, any break-glass account affected means block.
- `tokens.py`: SAML assertion and OIDC token checks (issuer, audience, recipient, validity window with 120 s skew, NameID format, required attributes, nonce, key id, scopes). Signatures are checked for presence, algorithm and key id; no cryptographic verification, the demo has no keys. SAML input is rejected if it has a DOCTYPE or exceeds 8 KB.
- `narrate.py` and `gateway.py`: tickets through the shared gateway; offline-tier answers are labelled and not used.
- Eval: `python -m itgd.evaluation` (exit 1 on regression). 16 drift snapshots (7 benign look-alikes), 15 token samples, 4 lifecycle events, 4 gate verdicts. The cases were written alongside the rules, so the scores show the rules are consistent, not how they would do on a real tenant.
- Tests: `pip install -e .[dev] && ruff check src tests && pytest -q`.
