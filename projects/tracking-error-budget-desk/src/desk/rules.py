"""Writes the Prometheus alerting rules from the same table the desk evaluates: python -m desk.rules"""

from .slo import RULES, SERVICES


def window(minutes: int) -> str:
    if minutes % 1440 == 0:
        return f"{minutes // 1440}d"
    return f"{minutes // 60}h" if minutes % 60 == 0 else f"{minutes}m"


def ratio(key: str, win: str) -> str:
    sel = f'service="{key}"'
    return f"(sum(rate(sli_errors_total{{{sel}}}[{win}])) / sum(rate(sli_events_total{{{sel}}}[{win}])))"


def render() -> str:
    out = ["groups:", "- name: slo-burn-rate", "  rules:"]
    for s in SERVICES:
        for r in RULES:
            long, short = window(r.long_min), window(r.short_min)
            limit = f"{r.factor:g} * {s.budget_ratio:.4f}"
            out += [
                f"  - alert: ErrorBudgetBurn_{s.key.replace('-', '_')}_{long}",
                f"    expr: {ratio(s.key, long)} > {limit} and {ratio(s.key, short)} > {limit}",
                f"    labels: {{severity: {r.severity}, service: {s.key}, squad: {s.squad.lower()}}}",
                "    annotations:",
                f'      summary: "{s.name} is burning its error budget {r.factor:g}x too fast over {long}"',
            ]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    print(render(), end="")
