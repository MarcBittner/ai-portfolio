# LLM API access desk

A platform team's path from "we want API access" to a first successful call. All teams, people, keys, prices and speeds are made up; no vendor is called and no model runs.

Live demo: https://llm-access-desk.demo.tanglement.ai

- Seven access rules (directory group, owners, secrets store, redaction, model size, budget) with one-click repair.
- Cost, tokens, answer time and the limits to set, for a small and a large model.
- A starter kit: provisioning plan, Python and PowerShell starters with retry and backoff, first-call steps.
- A rate-limit lab on a virtual clock that uses the starter's own wait rule.
- A reconciliation of issued keys against the directory and the declared settings, with a dry-run PowerShell plan.
- A guided tour; works on a phone.

## Run

```
pip install -e ".[dev]"
pytest -q
python -m accessdesk   # http://localhost:8080
```

## Limits

Nothing is provisioned: the admin calls a real platform needs (vendor organization API, directory, vault) are not connected, and `-Apply` in the fix plan stops with a message. Every request is stateless; the browser holds the applied fixes.
