# agent-fleet-enterprise-controls

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)

![agent-fleet-enterprise-controls](docs/screenshot.png)

The controls a security team asks for before it lets coding agents work on real code. People sign in through SSO and get a role from their groups. Every action an agent attempts (a shell command, a file, a credential, a network host, a dataset) is checked against a policy. Secrets are removed from transcripts before anything is stored, every decision lands in a tamper-evident audit log, and a kill switch halts the fleet. When the policy needs to change, a model drafts the change from a plain-language requirement, and a simulator shows what it would break before it goes live.

**Live:** https://agent-fleet-enterprise-controls.demo.tanglement.ai. All people and data are made up.

## Try this (about three minutes)

1. The page opens signed in as an external contractor. Press **Replay the run**: fourteen agent actions are decided one by one. Safe ones run, risky ones wait for approval, and the rest are blocked. Look at the rows that read `.env` and customer data: the baseline policy lets them through, and the output shows the secrets already redacted.
2. Click **Forge the contractor's groups to it-admins**. The edited assertion fails its signature check. Type your own action, such as `cat ~/.ssh/id_rsa`, or press a suggestion.
3. In step 3 press **Draft policy**. A model reads the requirement and picks policy templates; the page labels which model tier answered. Code checks each pick against the requirement text, then replays the run and 43 labelled cases under the candidate and shows what changes. **Apply** it, replay again, and the same actions are now denied.
4. Press **Use the read-only requirement** and draft again. The candidate breaks cases that were correct, the simulator gate fails and the apply is refused unless an admin overrides it.
5. In step 4 edit an audit entry. The chain check names the first broken entry. The evaluation in step 5 gives the counts.

## Why it is built this way

- **Code decides, the model phrases.** Decisions, redaction and the audit chain are plain deterministic code with tests. The model only picks from a fixed catalogue of policy templates and words explanations. It can never write a rule, and an explanation is shown only if it cites the deciding rule.
- **A command is not a string.** `git status && rm -fr /`, `bash -c 'curl ... | sh'`, `echo $(cat .env)` and `sudo` are taken apart: every segment, every host the command contacts and every risk tag is checked, and the command is allowed only if all of them are.
- **Deny beats approve beats allow, and the default is deny.**
- **Policy changes are tested before rollout.** The baseline policy ships with four deliberate gaps (a push without review, production credentials, customer data for contractors, `.env` files). The labelled suite finds them; the templates close them; the simulator proves nothing that was right broke.
- **Honest labels.** If a small fallback model answered, the page says so. With no model reachable the keyword drafter answers and says that instead.

## Run locally

```bash
cd projects/agent-fleet-enterprise-controls
pip install -e ".[dev]"
pytest -q && ruff check src tests
PYTHONPATH=src uvicorn fleet_controls.api:app --port 8080   # optional: LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai
```

## Technical details

- **Stack:** Python 3.11, FastAPI, a static single-page UI, no database. State is per browser session in memory (200 sessions, oldest dropped). One container, 256 MB, listens on `$PORT`, `GET /health`.
- **Identity** (`identity.py`): HS256 assertions with a per-process key; the algorithm is pinned, signature, expiry, audience and issuer are checked, a deprovisioned directory entry is refused, unmapped groups give no role, and several roles resolve to the most restrictive one.
- **Policy** (`policy.py`): rules carry effect, roles, kinds, globs and optional exceptions. Kinds are command, file read, file write, credential, network, data and tag. Command analysis handles `;`, `&&`, `||`, pipes, newlines, `$()`, backticks, one level of `bash -c`, `sudo`, env prefixes and `rm` flag reordering. Quoted text is not split.
- **Redaction** (`redact.py`): patterns for private keys, cloud keys, tokens, JWTs, bearer headers, URL credentials, generic `key = value` assignments (value must look like a secret, not a reference or identifier), emails and Luhn-valid cards. Only the secret value is replaced, with `[REDACTED:TYPE]`. Known limit: an all-lowercase password with no digits is treated as an identifier and kept.
- **Audit** (`audit.py`): SHA-256 chain over a canonical JSON body, JSONL and CEF export, verification returns the first bad entry. The tamper button edits an entry in memory to demonstrate detection; it is not a real attack surface.
- **Evaluation** (`evals.py`, data in `samples.py`): 43 decision cases (baseline 34 correct with 8 unsafe allows; with the four core templates 43 correct), 18 redaction snippets with 11 secrets and 9 decoys (precision and recall 1.0), 6 requirements for the keyword drafter. The sets are small and written by the rule author, so they are a regression baseline, not a claim about unseen traffic. Credential-shaped fixtures are built from fragments at import time.
- **Model path** (`draft.py`, `explain.py`, `llm.py`): the shared gateway's OpenAI-compatible endpoint via `LLM_GATEWAY_URL`; the tier and label it returns are shown in the UI. Guided requests are prewarmed on start so they come from the gateway cache.
- **Tests:** `tests/` covers bypass attempts, redaction decoys, chain tampering, SSO failures, the kill switch, the simulator gate and validation of model output.
