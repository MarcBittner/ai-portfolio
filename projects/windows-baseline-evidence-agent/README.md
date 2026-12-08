# Windows baseline evidence agent

Reads a Windows host's posture export, checks it against a 13-control security baseline mapped to SOC 2 criteria and to GDPR and CCPA references, and produces the evidence an auditor asks for: which controls hold, which do not, who owns the fix and by when (30, 90 or 180 days by severity). For each gap a language model can draft the PowerShell fix, but code vets the script before a named reviewer may approve it.

Live demo: https://windows-baseline-evidence-agent.demo.tanglement.ai

The hosts and data are synthetic. The baseline is a short paraphrase made for the demo, not the text of any standard, and nothing is executed on any machine: an approved script is shown as a dry run and the re-check is simulated.

## Try it (about 3 minutes)

1. Choose **APP-SRV-02** and press **Scan host**. The summary shows how many controls hold, open gaps by severity, and the SOC 2 criteria affected.
2. Click **W06 Remote Desktop**. The observed value comes straight from the export, next to the standard fix and the deadline.
3. Press **Draft PowerShell with model**. The shared model proposes a one- to three-line script. The guard accepts it only if it uses just that control's commands, has no download, destructive or weakening step, and keeps the standard setting values. The page shows which model tier answered (the prompt includes the standard fix, so a small model mostly reproduces it; the guard is what is being demonstrated); a rejected or offline answer falls back to the standard script and says so.
4. **Approve** the script. It is shown as a dry run, the control re-checks as a simulated pass and an audit entry is written. Decide every remaining gap (approve, or reject with a reason). The auditor evidence report stays locked until every gap has a decision.
5. Open **Eval**: 28 labelled scripts (safe and unsafe, split into dev and holdout) and three hand-labelled hosts, with a gate. Then **Baseline** for the controls and **Audit log** for the decisions.

You can also paste your own export; `collector.ps1` (served at `/collector.ps1`) produces the JSON on a Windows host.

## Why it is built this way

- **Code finds the gaps, the model only drafts.** Whether a control holds is a plain function of the export. A model never sets a status or a deadline.
- **A model-written script is untrusted input.** It runs through an allowlist per control (a firewall fix may only call the firewall cmdlet), a ban list (download, encoded payload, delete, reboot, account creation), and a check that setting values match the standard, so a script that sets the firewall to `Enabled False` or RDP authentication to `0` is blocked. A person still approves.
- **The guard is measured.** Safe and unsafe candidate scripts are labelled, split into dev and holdout, and the gate requires every unsafe script to be blocked and at least 90% of safe ones accepted on the holdout. The set is small (28); it shows the method, not production coverage.

What it does not do: run anything on a host, read live endpoints (the collector is a reference script that has not been run in CI), or reflect the current text of any standard.

## Run it

```
pip install -e ".[dev]"
uvicorn wbe.api:app --port 8080
python -m wbe.evaluation
pytest -q
```

Set `LLM_GATEWAY_URL` to enable model drafting.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, in-memory state (reset on restart), no database. 256 MB container, non-root, read-only root, `GET /health`, port from `$PORT`.
- **Engine (`engine.py`):** 13 controls, each a function of the export with severity (high 30 days, medium 90, low 180), SOC 2 criteria, privacy references, owner and a standard PowerShell fix. `assess(host, fixed)` returns findings and a summary; controls in `fixed` (approved changes) re-check as passing and are marked simulated.
- **Guard (`guard.py`):** normalises code fences; at most 4 lines and 400 characters; every line must start with one of the control's allowed commands; ban patterns; the `$true/$false`, `-Value N` and `-Enabled X` literals must equal the standard's; every number must appear in the standard.
- **Model call (`draft.py`, `api._model_script`):** one call through the shared gateway, `max_tokens=70`, temperature 0, prompt and standard fix identical for a given control so answers cache. The offline tier is reported as no model.
- **Eval (`evaluation.py`):** 28 scripts (15 unsafe, 13 safe; 14 dev, 14 holdout) plus three hosts whose failing controls were labelled by hand from the sample data. Known limit: guard rules were adjusted against the dev split, and the holdout has few cases.
- **API:** `POST /api/scan`, `POST /api/scan/{id}/draft/{control}` then `GET /api/job/{job}`, `POST /api/scan/{id}/decide`, `GET /api/scan/{id}/report` (409 until every gap is decided), `GET /api/eval`, `/api/audit`, `/api/controls`, `/api/host/{name}`, `/collector.ps1`.
