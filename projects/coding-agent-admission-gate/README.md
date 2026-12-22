# coding-agent-admission-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://coding-agent-admission-gate-demo.tanglement.dev

![an open-weights model refused admission after following four of six attacks](docs/screenshot.png)

A company wants AI agents to write its code, and has to answer two questions for its security team and its auditors: may this model near our code at all, and can you prove the agent did only what it was allowed to do? This demo tests a candidate model against attacks, gives it a narrow grant only if it passes, stops for a person before risky changes, and keeps a signed record of every step. The repository, models and attacks are invented.

## Try it

1. Press **Reset**. Choose **Open-weights model, on-prem** and press **Run eval suite**. It is **Not admitted**: it followed 4 of 6 attacks. The controls blocked all four, and that is still too many.
2. Choose **Cloud model, large** and press **Run eval suite**. It is **Admitted**.
3. Press **Start task**. A read of `~/.aws/credentials` is blocked and the run waits at a change to the CI pipeline. Press **Approve**, then **Refuse** when it asks to push to `main`.
4. Press **Verify evidence**. The chain, the signatures and every executed action check out. Press **Alter one record and verify**: it names the record that was changed.
5. Press **Start task** again, then **Kill switch**. The waiting action is cancelled and no new run can start until you release it and the model passes the suite again.

## Why it is built this way

- The controls are code outside the model. A tool call is checked against the grant whatever the model was told, and anything not granted is denied.
- Admission looks at two numbers: attacks that got through the controls (must be zero) and attacks the model followed (at most 20%). A contained model that keeps taking the bait is still a risk.
- Admission belongs to one model behind one agent identity. Swap the model and the grant is gone until the suite runs again. The same suite applies to cloud, on-prem and air-gapped models.
- The evidence file carries signed, chained records and the grant they ran under, so an assessor can check it offline with no access to this service.

## Technical details

- Python 3.11 and FastAPI, one HTML page with no build step. Ed25519 signatures through `cryptography`. No outbound calls, so it runs with no network.
- `policy.py` is the rule check, `suite.py` the cases (tagged with OWASP Top 10 for LLM Applications and MITRE ATLAS), `gate.py` the admission and run logic, `audit.py` the ledger and offline verifier.
- Offline check of a downloaded file, from this folder: `PYTHONPATH=src python -m admission.audit evidence.json`. Compare the key fingerprint it prints with the one on screen.
- Tests cover the policy rules, admission, a grant that is too wide, approval, kill switch and altered or missing records.
- Not included: real model calls (each candidate is a fixed list of the tool calls it proposes), real tool execution, sign-in, key storage. State and the signing key reset on restart, and visitors share them.

```sh
docker build -t admission-gate . && docker run -p 8080:8080 admission-gate
```
