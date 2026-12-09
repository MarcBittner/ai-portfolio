from dataclasses import dataclass


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    blurb: str
    text: str


def _doc(title: str, errors: list[int], providers: str, deadline: int, orgs: str, used: int = 30) -> str:
    return f"""title: {title}
service: page-assistant-backend
slo: {{target: 99.9, window_days: 30}}
traffic:
  requests_per_hour: 100000
  budget_used_before_pct: {used}
  errors: {errors}
providers:
{providers}
deadline_ms: {deadline}
capacity_rpm: 6000
orgs:
{orgs}
"""


QUIET = [40, 55, 38, 60, 45, 52, 41, 47, 58, 44, 39, 50, 62, 48, 43, 51, 57, 46, 42, 54, 49, 53, 45, 47]
OUTAGE = [*QUIET[:16], 70, 90, 400, 900, 1700, 1800, 1600, 1700]

SCENARIOS = {s.id: s for s in [
    Scenario("provider-outage", "Provider outage, weak failover", "Errors jump for the last hours. One provider, slow fallbacks, an org with no limit and one over its limit.", _doc(
        "Provider outage", OUTAGE,
        "  - {name: primary-model, family: vendor-a, availability: 99.5, p95_ms: 1800, timeout_ms: 4000}\n  - {name: primary-model-b, family: vendor-a, availability: 99.4, p95_ms: 2200, timeout_ms: 4000}\n  - {name: small-model, family: vendor-b, availability: 99.0, p95_ms: 900, timeout_ms: 2000}",
        6000, "  - {name: acme-health, peak_rpm: 2300}\n  - {name: globex-retail, limit_rpm: 800, peak_rpm: 1100}\n  - {name: initech, limit_rpm: 3000, peak_rpm: 2800}", 45)),
    Scenario("single-provider", "Single provider, quiet day", "No incident, but one provider cannot meet the objective, and the budget is nearly gone from earlier weeks.", _doc(
        "Single provider", QUIET, "  - {name: primary-model, family: vendor-a, availability: 99.5, p95_ms: 1800, timeout_ms: 4000}", 6000,
        "  - {name: acme-health, limit_rpm: 2000, peak_rpm: 1500}", 80)),
    Scenario("healthy-service", "Healthy service (control)", "Two independent providers inside the deadline, limits set, burn low. Expect no findings.", _doc(
        "Healthy service", QUIET,
        "  - {name: primary-model, family: vendor-a, availability: 99.8, p95_ms: 1800, timeout_ms: 2700}\n  - {name: second-model, family: vendor-b, availability: 99.7, p95_ms: 1500, timeout_ms: 2250}", 6000,
        "  - {name: acme-health, limit_rpm: 2000, peak_rpm: 1500}\n  - {name: globex-retail, limit_rpm: 800, peak_rpm: 700}", 20)),
]}
