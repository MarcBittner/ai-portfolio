# IT config as code pipeline

An IT team's settings usually live in four admin consoles, and changes happen by clicking. This demo keeps them in Git instead. A change is a pull request, checked before it can lock anyone out or weaken security; edits made directly in a console show up as drift; and certificates are flagged before they expire.

**Live:** https://it-config-as-code-pipeline.demo.tanglement.ai (a synthetic company; no real tenant is contacted).

![A pull request staged because it would lock out three admins](docs/screenshot.png)

## Try it (about three minutes)

1. The page opens on a pull request that requires security keys for admins. Three admins have none, so it may only go to a pilot ring, and the page says what to do first.
2. Open **Open file sharing so a vendor can upload**. Blocked: it breaks the security baseline and does not say how to undo itself.
3. Open **Shorten sessions**. Approve as the author: refused. Approve as the owner of that platform: merged and logged.
4. **Drift**: some settings were changed directly in a console. Revert one, or turn it into a pull request, where it faces the same checks.
5. **Expiry**: what runs out next, what breaks when it does, and which items have no owner or runbook.
6. Press **Explain to non-engineers** on any pull request for a short plain-language notice: the change, the risk, the way back.

## Why it is built this way

- **One framework, many owners.** Each platform keeps its owner, who approves changes to it. The checks, approval rule and log are shared.
- **Code decides, the model explains.** Verdicts come from small tested rules. The model only writes the notice, and code rejects it if it adds a number, calls a blocked change safe or leaves out the way back.
- **Impact before rules pass.** A change can be secure and still lock people out, so who is affected is computed from the fleet and the rollout is staged.
- **Console edits are not silently undone.** Some are fixes made in a hurry. Each is reverted or proposed as code by a person.

## Run locally

```bash
cd projects/it-config-as-code-pipeline
pip install -e .[dev]
uvicorn itcac.api:app --port 8080
ruff check src tests && pytest -q
python -m itcac.evaluate
```

## Technical details

- Python 3.11, FastAPI, one static page, no database. State is rebuilt on start. One container, 256 MB.
- `estate.py`: ten settings across Okta, Jamf, Intune and Google Workspace, the console edits, a synthetic fleet and five certificates.
- `review.py`: the CI checks (schema, security baseline, rollback written, lockout impact) and the verdict: ready, stage or block.
- `pipeline.py`: approval rule (never the author), merge, drift, revert, adopt-as-pull-request, expiry bands, hash-chained log.
- `narrate.py`, `gateway.py`: the notice through a shared free LLM gateway (`LLM_GATEWAY_URL`), checked by code, with the tier shown.
- `evaluate.py`: 17 labelled pull requests and the planted drift; exits 1 on any miss. The cases were written with the rules, so they catch regressions and do not measure coverage.
- Limits: nothing calls a real vendor API. A real build would express each setting with the vendors' Terraform providers or APIs, run these checks in CI on the plan output, and run drift on a schedule. Approvers are typed names, not authenticated identities.
