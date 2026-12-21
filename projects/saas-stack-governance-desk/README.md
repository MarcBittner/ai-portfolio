# SaaS stack governance desk

A small remote organization usually finds out what it runs when an auditor asks. This desk starts from one registry of every system, with an owner, the data it holds, whether it sits behind single sign-on and MFA, what it costs and who uses it, and answers three questions from it.

1. **What do we run and who owns it?** Registry, data flows between systems, and the gaps: no owner, sensitive data outside sign-on, no data processing agreement, no MFA.
2. **What should we stop paying for?** Tools that overlap in one category are folded into the one with SOC 2 on file and SSO. Seats under 50% use are right-sized. Each action shows the yearly saving.
3. **Which SOC 2 controls could an auditor sample today?** A control is credited only when no system fails it and evidence is on file. A control that is merely claimed stays "claimed". The plan orders the fixes by week with an owner.

## Try it

1. Open the live page. The seeded registry is invented: 16 systems for a 60-person remote nonprofit.
2. **Registry**: three systems have no owner; the training platform holds personal data with no sign-on and no agreement.
3. **Stack**: two duplicate CRM and newsletter tools fold into the vendors with SOC 2; idle seats are right-sized.
4. **SOC 2**: see which controls are credited and what evidence is missing.
5. In the JSON box assign `"owner": "it"` to the three unowned systems and press Assess. CC2.1 flips to evidenced.

## Technical details

- Python 3.11, FastAPI, one static page. No database; the registry is posted to `POST /api/assess` on every run. `GET /api/sample` returns the seed, `GET /health` is the probe.
- `src/ssg/core.py` holds the rules: `validate`, `inventory`, `rationalize`, `soc2`, `plan`. Deterministic, no model call, so every number is reproducible from the registry.
- Criteria ids (CC2.1, CC6.1, CC6.6, CC9.2, CC4.1) follow the SOC 2 Trust Services Criteria numbering; the five controls are an illustrative subset for planning, not the standard text or an audit opinion.
- Savings assume a retired tool's users move to the kept tool at no extra seat cost and right-sized seats keep 15% headroom; migration effort is not priced.
- Tests: `pip install -e ".[dev]" && pytest`.
