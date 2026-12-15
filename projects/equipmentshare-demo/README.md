# equipmentshare-demo: T3 domain-team delivery review

An engineering manager opens one page for four domain teams on a telematics-and-rentals platform and prepares the monthly business review: which product commitments are on track, where each team's time goes, what to change next.

**All data is synthetic.** The four teams (Telematics ingest, Fleet service and maintenance, Rental marketplace, In-cab driver safety), their people, pull requests and commitments are invented. No real EquipmentShare data is used, and adopting a target changes nothing outside the page.

## Why this fits EquipmentShare

The Engineering Manager role owns delivery outcomes for domain teams on the T3 platform, split across US time zones and the UK, with Kafka and Kinesis consumers, a GraphQL and React storefront and in-cab safety work. This demo is built around that shape:

- The same six weeks of pull requests produce **four different answers**: Telematics ingest is slowed by CI (a flaky local-Kafka integration suite), the marketplace by waiting for a release train, driver safety by the US/UK review handoff, and fleet service has no clear slow stage, so the page declines to set a target.
- The **handoff metric is computed, not asserted**: review wait beyond what a same-zone reviewer would have had, replayed against a second reviewer rota in each zone.
- Targets are two metrics at least 20 percent better than baseline, **checked by code**. Blaming coding speed, counting lines of code, committing to one number or promising five times the throughput are rejected with the reason.
- The export is the one page a manager brings to a business review.

## Screens

1. **Org view** (`#/`): 3 of 5 Q1 commitments on track, four team cards with median cycle time, merged PRs a week, deploy windows a week, slowest stage and time-zone loss. Click a team.
2. **Team drill** (`#/team/<id>`): stage breakdown, US/UK review handoff with a rota replay, the eight oldest open PRs, two checked targets with a plan, bad-proposal and own-target checks, adopt (simulated).
3. **Business review** (`/export`): commitment vs delivered, baseline, the two targets (adopted or proposed) and the process change per team, A4 printable.

State is per visitor (cookie), reset on page load and by **Reset demo**; the audit table never shows another visitor's rows.

## Run it

```bash
cd projects/equipmentshare-demo
pip install -e ".[dev]"
PYTHONPATH=src uvicorn t3review.api:app --port 8080
PYTHONPATH=src python -m t3review.evaluate   # 10-case gate, exits 1 on failure
pytest -q
```

## Technical details

- Python 3.11, FastAPI, one static page, no model call. 256 MB container, `GET /health`, `$PORT`.
- Pull requests are generated from fixed seeds. Timestamps are hours since a fixed Monday in UTC; authors and reviewers sit in US Pacific, US Eastern or UK working hours (9 to 18, weekdays, December offsets).
- Cycle time = median hours from first commit to release; throughput = merged PRs a week; deploy windows = distinct half-days with a release, per week.
- Bottleneck: the largest stage other than coding, only if at least 1.2 times the next one and there are 20 or more PRs.
- Eval gate (`evaluate.py`, 10 cases): three teams verify, one abstains, six bad proposals are rejected.
