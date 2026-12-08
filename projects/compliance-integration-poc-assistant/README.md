# compliance-integration-poc-assistant

A pre-sales assistant for compliance automation. Give it a prospect's stack (cloud, identity, version control, device management), a few discovery notes and the frameworks they must meet. It works out which controls can be checked automatically, what stays manual, drafts the read-only integration design and the access request, and proves the design against recorded API responses before calling it ready. When a connector fails, it reads the call log and names the cause.

**Live:** https://compliance-poc.demo.tanglement.ai (synthetic prospects; nothing here is real customer data).

## Try this (about 3 minutes)

1. Open the page and press **1. Meridian: a clean evaluation**. You get the steps with owners, the risks (each with the note it came from), coverage per framework (which controls an automated check supports and which stay manual), the integration design, and a READY status that appears only after every check ran. The design also shows what the first read-only scan already found, such as a bucket without encryption.
2. Press **2. Tallgrass: what can not be automated**. The design is READY but coverage is low, and each manual control says which connector would unlock it. That is the honest conversation to have before a purchase.
3. Press **3. Harborview: the evaluation is blocked**. The design is BLOCKED, never marked ready, and the validator says which checks could not run. The diagnosis reads the call log: an organization-level policy explicitly denies the cloud read, and a personal token is rejected by single sign-on. Each comes with the exact fix to ask for.
4. Press **4. Show the eval**: per-cause numbers, the cases it gets wrong, designs wrongly marked ready (must be 0), and the gate.
5. Paste your own log lines into step 3 and press Diagnose. Unclear input gets "inconclusive", not a guess.

Tick the optional box to let a free hosted model word the summary, the access request email and the diagnosis. The page says which model answered, says when the shared model was busy or over its limit, and says when its answer was rejected.

## Why it is built this way

- **The code decides; the model words.** Coverage, readiness and root cause come from tested rules. A model's access-request email is kept only if it names exactly the permissions requested and no others; its summary only if every number in it matches the computed ones; its diagnosis wording only if it quotes the evidence.
- **Least privilege, read-only, shown up front.** Every permission is listed, checked to be read-only, and compared with what the customer's admin approved.
- **A check that could not run never counts.** Coverage is reported twice: what the stack could support, and what the validator proved on recorded responses.
- **Everything shown has a source.** Every risk lists the note or system it was derived from.
- **Works offline.** No key is needed; the free model is an optional switch.

## Run locally

```bash
cd projects/compliance-integration-poc-assistant
./run.sh setup
./run.sh demo      # three prospects in the terminal
./run.sh serve     # http://127.0.0.1:8022
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; static page, no build step. In-memory data, no database. Container: `Dockerfile`, serves on `$PORT`, `GET /health`.
- `catalog.py`: 7 connectors and 11 automated checks. Each check lists its least-privilege permissions and the SOC 2, ISO 27001 and HIPAA controls it supports. `read_only` rejects write verbs and wildcards by tokenizing the permission name.
- `checks.py`: runs one check on one recorded API response. Outcomes: pass, fail (a finding about the customer), or error (HTTP error, missing or malformed sample).
- `coverage.py`: per framework control, automated when a check from a connected system supports it, otherwise manual with the connectors that would unlock it.
- `plan.py`: steps with owners; risks from regex rules over notes, systems without a connector, and manual-control gaps, each with sources.
- `integrate.py`: builds the design (one entry per connector) and `validate`: read-only, approved by the customer, permissions cover each check, each check runs on its recorded sample. Ready only if nothing fails. Coverage after validation counts only checks that ran.
- `diagnose.py`: regex signatures over connector call logs (service control policy deny, trust policy or external id, missing scope, SSO not authorized, admin consent, IP allow list, expired token, rate limit). Priority order; lower-priority causes are listed as also seen; no signature gives `inconclusive`.
- `llm.py`: client for the shared gateway (`LLM_GATEWAY_URL`, `POST /v1/chat/completions`), visitor id forwarded. Retries when the gateway answers "busy", labels small-model and offline tiers, discards the gateway's offline text. The small CPU model can take a minute on first use; identical requests are then cached by the gateway.
- `evaluate.py`: 27 labelled logs over 8 causes plus healthy and inconclusive (two the rules miss on purpose), 10 validator cases (three prospects as recorded and seven mutations: write permission, fewer approvals, dropped permission, missing or malformed sample, connector not in the stack, foreign check), coverage numbers and risk sources. Gate: accuracy at least 0.9, no design wrongly marked ready, every risk sourced. Cases are authored alongside the rules, so this is a regression guard, not a benchmark.
- Limits: responses are recorded fixtures, not live provider calls; control mappings are simplified for the demo and are not an audit opinion.
