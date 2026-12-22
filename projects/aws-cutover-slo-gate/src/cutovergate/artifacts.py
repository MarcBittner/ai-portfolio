"""Files the gate hands to the team: Prometheus rules, the Terraform change and a post-incident draft."""

from . import canary, slo
from .services import SERVICES, Service


def _rule(svc: Service, sli: str, target: float, long: str, short: str, burn: float, severity: str) -> str:
    def expr(window: str) -> str:
        sel = f'service="{svc.key}",side="aws"'
        total = f"sum(rate(http_requests_total{{{sel}}}[{window}]))"
        if sli == "availability":
            bad = f'sum(rate(http_requests_total{{{sel},code=~"5.."}}[{window}]))'
        else:
            le = svc.latency_ms / 1000
            bad = f'({total} - sum(rate(http_request_duration_seconds_bucket{{{sel},le="{le:g}"}}[{window}])))'
        return f"{bad} / {total} > {burn} * {1 - target:.3f}"

    name = "".join(w.title() for w in svc.key.split("-"))
    return (
        f"      - alert: {name}{sli.title()}Burn{severity.title()}\n"
        f"        expr: |\n"
        f"          ({expr(long)})\n"
        f"          and\n"
        f"          ({expr(short)})\n"
        f"        labels:\n"
        f"          severity: {severity}\n"
        f"          service: {svc.key}\n"
        f"        annotations:\n"
        f'          summary: "{svc.name}: {sli} error budget burning {burn}x in AWS. Set aws_weight back to 0."\n'
    )


def prometheus_rules(svc: Service) -> str:
    rules = "".join(
        _rule(svc, sli, target, long, short, burn, severity)
        for sli, target in (("availability", svc.availability_slo), ("latency", svc.latency_slo))
        for long, short, burn, severity in (("1h", "5m", slo.PAGE_BURN, "page"), ("6h", "30m", slo.TICKET_BURN, "ticket"))
    )
    return f"groups:\n  - name: {svc.key}-slo\n    rules:\n{rules}"


def all_rules() -> str:
    body = "".join(prometheus_rules(s).removeprefix("groups:\n") for s in SERVICES.values())
    return f"groups:\n{body}"


def terraform_change(service: str, weight: int) -> str:
    return (
        "# infra/weights.auto.tfvars\n"
        "aws_weight = {\n"
        f'  "{service}" = {weight}   # on-premises receives {100 - weight}\n'
        "}\n\n"
        "# Applied by the Route 53 weighted records in infra/main.tf:\n"
        f"#   terraform plan -target='aws_route53_record.aws[\"{service}\"]'\n"
    )


def postmortem(result: dict) -> str:
    svc = SERVICES[result["service"]]
    if result["decision"] != "ROLL_BACK" or not svc.fault:
        raise ValueError("a post-incident draft is only written for a step that was rolled back")
    worst = max(result["checks"], key=lambda c: c["burn_1h"])
    minute = result["paged_at_minute"]
    actions = "\n".join(f"- [ ] {a} Owner: unassigned. Due: unassigned." for a in svc.fault.actions)
    return (
        f"# Blameless post-incident review (draft): {svc.name}\n\n"
        f"## Summary\n{svc.fault.what_happened} {result['weight']}% of traffic was on AWS.\n\n"
        f"## Who was affected\n{svc.used_by}.\n\n"
        f"## Timeline (minutes after the traffic shift)\n"
        f"- 0: traffic weight set to {result['weight']}% AWS\n"
        f"- {minute}: page alert fired on the 1 hour and 5 minute burn rates\n"
        f"- {minute}: gate returned ROLL BACK; on-premises still serving\n\n"
        f"## Impact\n{worst['sli'].title()} burn rate over the hour: {worst['burn_1h']:.0f}x. "
        f"30 day availability budget left: {result['budget_left']:.0%}.\n\n"
        f"## Contributing cause\n{svc.fault.cause}\n\n"
        f"## What helped\nTraffic was split by weight, so the old path was still warm and one change put it back.\n\n"
        f"## Corrective actions\n{actions}\n"
    )


def metrics() -> str:
    """Prometheus exposition of a first-step canary for every service, before any fix."""
    out = ["# HELP cutover_canary_requests Requests in the last simulated hour.", "# TYPE cutover_canary_requests gauge"]
    burns = ["# HELP cutover_burn_rate_1h Error budget burn rate on the AWS side.", "# TYPE cutover_burn_rate_1h gauge"]
    for svc in SERVICES.values():
        result = canary.run(svc, 5)
        for side, data in result["sides"].items():
            out.append(f'cutover_canary_requests{{service="{svc.key}",side="{side}"}} {data["requests"]}')
        for check in result["checks"]:
            burns.append(f'cutover_burn_rate_1h{{service="{svc.key}",sli="{check["sli"]}"}} {check["burn_1h"]}')
    return "\n".join(out + burns) + "\n"
