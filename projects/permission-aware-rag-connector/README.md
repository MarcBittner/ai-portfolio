# Permission-aware RAG connector

An assistant over a company's own documents is only safe if it never reads for a person what that person may not read. This is a small, complete connector built the way it would be installed at a regulated customer: it learns an undocumented data export, answers within each user's permissions, shuts when it cannot be sure, and comes with an acceptance run, a runbook and install files.

Live: https://permission-aware-rag-connector.demo.tanglement.ai (the company and all data are made up)

## Try it (about 3 minutes)

1. **Connect a source.** Press *Propose mapping*. A model suggests which field is the id, the text and the access list; code checks the suggestion against the data. Then press *Try a plausible but wrong mapping*: a "who viewed this" column is not an access list, so nothing is indexed.
2. **Ask as different people.** As Ana (compliance), ask why there is an alert on the Harbor Rail trade. Ask the same as Dev (contractor): he gets the same reply he would get if the record did not exist.
3. **Break it.** Edit the token to add a group, let it expire, or take the source sync down. Each is refused.
4. **Read the audit log**, then edit one entry on a copy: the chain shows where.
5. **Run acceptance**, then run it with the permission filter removed and watch it fail.
6. **Open the install files**: Helm chart, Terraform, runbook.

## Why it is built this way

- **Permissions are applied before search**, so a restricted record never reaches ranking or the model. No prompt can talk the model into showing what it was never given.
- **The model proposes, code decides.** Mappings are validated against the data; answers must cite a retrieved record and may not state a number the records do not contain.
- **Fail closed.** A missing access list, a record that carries instructions aimed at the model, a stale permission snapshot or a bad token means no answer.
- **Telemetry without content.** The log holds user, record ids and verdicts, never questions or document text.
- **The customer can check it themselves**, with one command, after every change.

## Technical details

Python 3.11, FastAPI, one static page, no database. 256 MB container, non-root, read-only filesystem.

| Part | File |
|---|---|
| Field mapping: model proposal, validation, redaction, quarantine | `src/ragconnector/mapping.py` |
| Signed short-lived tokens with directory groups | `src/ragconnector/identity.py` |
| Permission filter, term-overlap ranking, answer checks | `src/ragconnector/answer.py` |
| Hash-chained audit log | `src/ragconnector/audit.py` |
| Acceptance run | `src/ragconnector/evals.py` |
| Helm chart, Terraform, runbook | `src/ragconnector/deploy/` |

Run it:

```
pip install -e .[dev]
uvicorn ragconnector.api:app --port 8080
python -m ragconnector.evals    # exit code 1 if any check fails
pytest -q
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible gateway to enable the model. Without it, mappings come from name-matching rules and answers quote the record, and the page says so. The public demo uses a small free model on a CPU, which is slow and often rejected by the checks; that is shown, not hidden.

Limits: the token signer is a stand-in for a real identity provider (production would verify its published keys); search is term overlap rather than embeddings; secret detection covers two patterns; the audit log lives in memory in one process; the install files are validated but have not been applied to a customer cluster.
