# cyble-demo: exposure briefing for an executive team

A CTO-level exposure brief for a **synthetic** company (`acme-demo.example`). It shows how a technical leader turns external signals into a roadmap, KPIs and a board paragraph. Everything is invented: hosts, people, breach corpus, dates (fixed as of 2026-12-15).

## Why this fits Cyble

Cyble sells threat intelligence through Odin (attack-surface monitoring), AmIBreached (exposed credentials) and MalwareAnalyzer. The CTO role leads engineering and sales with the COO, CISO and CEO, so the hard part is not collecting signals, it is turning them into priorities a leadership team can act on. This demo mirrors the Odin plus AmIBreached shape and spends its effort on the layer above: owners, KPIs, effort versus impact, and a summary a board can read.

## Screens

1. **Brief**: posture dial (88/100, grade B, white on dark for contrast), headline counts, and an optional "scan a domain you own" box (passive certificate-log lookup, disabled unless `CYBLE_LIVE_SCAN=1`).
2. **Exposure feed**, three tabs: external assets (40 hosts, 6 certificates expiring within 30 days, 3 forgotten staging hosts with no owner), exposed credentials (14 hits on 9 accounts, masked, "synthetic breach #12" and others), and 15 findings mapped to SOC 2 criteria.
3. **CTO view**: mean time to remediate, open critical count, % assets monitored, 12-week sparkline, top 3 roadmap items ranked by posture points per engineer-day, and a board summary written by code from those numbers.

## Interactions that change state

- Set a finding to remediated or accepted: score, grade, critical count, MTTR, roadmap and board summary all move.
- Claim and monitor a host: coverage rises, forgotten-host count falls.
- Force a credential reset: resetting every admin-role account closes the linked critical finding; resetting all 9 accounts closes the MFA finding.
- "Reset demo data" restores the seed.

## Honest framing

Passive certificate-log style recon plus synthetic data. No dark-web collection, no third-party scan by default. The SOC 2 mapping is an illustrative demo mapping; no SOC 2 or ISO 27001 certification is claimed.

## Run

```
pip install -e ".[dev]"
uvicorn cyble_demo.api:app --app-dir src --port 8080   # /health, /
pytest
```

API: `GET /api/brief|assets|credentials|findings|cto`, `POST /api/findings/{id}/status`, `/api/assets/{name}/claim`, `/api/credentials/{id}/reset`, `/api/reset`, `/api/scan-own`.
