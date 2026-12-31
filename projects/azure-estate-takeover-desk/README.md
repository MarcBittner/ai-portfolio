# Estate takeover desk

For whoever inherits Windows and Linux servers with thin documentation and has to move them to Azure.

- Ranks the servers by risk and says why.
- Orders them into migration waves by their dependencies; each wave is GO or NO-GO (restore test, rollback, certificate).
- Writes a runbook with PowerShell or Bash checks and the way back.
- Writes Terraform remote-state and `import` blocks, and lists drift between code and live settings.

All data is made up. Nothing connects to Azure; the Terraform and commands are drafts that have not been run against a subscription.

## Run

```
pip install -e ".[dev]"
uvicorn takeover.api:app --app-dir src --port 8080
pytest
```
