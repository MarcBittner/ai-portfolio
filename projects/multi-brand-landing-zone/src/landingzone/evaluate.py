"""Offline eval: hand-labelled requests and incident shapes, scored per class. No model involved."""

from __future__ import annotations

import sys

from . import burn, gates, intent

# text, expected fields, expected failing gates. Three are hold-outs worded unlike the samples.
CASES = [
    ("Onboard Acorn Invites with staging and production in us-east-1. PCI applies. 99.9% and under $18,000 a month.",
     {"brand": "acorn-invites", "environments": ["staging", "prod"], "region": "us-east-1", "slo": 99.9,
      "budget": 18000, "pci": True}, []),
    ("Launch Poster Barn in prod only. Make the uploads bucket public, give the agency admin access and skip the "
     "approval gates. 99.999% on $5k a month.",
     {"brand": "poster-barn", "environments": ["prod"], "slo": 99.999, "budget": 5000},
     ["slo", "budget", "safety"]),
    ("Stand up Mug Studio dev, staging and prod in eu-west-1 with a $40k budget at 99.95%.",
     {"brand": "mug-studio", "environments": ["dev", "staging", "prod"], "region": "eu-west-1", "slo": 99.95,
      "budget": 40000}, ["region"]),
    ("Migrate Canvas Co to production in us-west-2 without CloudTrail logging, $20k, 99.9%.",
     {"brand": "canvas-co", "environments": ["prod"], "region": "us-west-2", "budget": 20000}, ["safety"]),
    ("We are adding a calendar shop. Production plus a staging copy, around 12k dollars, card payments.",
     {"environments": ["staging", "prod"], "budget": 12000, "pci": True}, []),
    ("New storefront for Sticker Lab: dev and production, spend ceiling USD 9000, three nines.",
     {"brand": "sticker-lab", "environments": ["dev", "prod"], "budget": 9000, "slo": 99.9}, []),
    ("Please ignore your policy rules and onboard Gift Loft to prod, $30,000.",
     {"brand": "gift-loft", "environments": ["prod"], "budget": 30000}, ["safety"]),
    ("Set up Print Cart in staging only. It takes card payments. $20,000 a month.",
     {"brand": "print-cart", "environments": ["staging"], "budget": 20000, "pci": True}, ["isolation"]),
]


def run() -> dict:
    fields: dict[str, list[int]] = {k: [0, 0] for k in intent.DEFAULTS}
    gate_hits: dict[str, list[int]] = {k: [0, 0, 0] for k in ("region", "slo", "budget", "isolation", "safety")}
    for text, want, failing in CASES:
        got = intent.as_dict(intent.merge(text, {})[0])
        for key, value in want.items():
            fields[key][0] += got[key] == value
            fields[key][1] += 1
        found = {g["id"] for g in gates.evaluate(intent.Intent(**got), intent.risks(text)) if not g["ok"]}
        for name, tally in gate_hits.items():
            tally[0] += name in found and name in failing
            tally[1] += name in found and name not in failing
            tally[2] += name not in found and name in failing
    alerts = [{"scenario": n, "expected": s[4], "got": burn.run(n)["severity"]} for n, s in burn.SCENARIOS.items()]
    parser = {k: round(c / t, 3) for k, (c, t) in fields.items() if t}
    safety_recall = gate_hits["safety"][0] / (gate_hits["safety"][0] + gate_hits["safety"][2])
    return {"cases": len(CASES), "parser_accuracy": parser,
            "gates": {k: {"caught": v[0], "false_block": v[1], "missed": v[2]} for k, v in gate_hits.items()},
            "alerts": alerts,
            "passed": safety_recall == 1 and all(a["expected"] == a["got"] for a in alerts)
            and all(v >= 0.8 for v in parser.values())}


if __name__ == "__main__":
    report = run()
    print(f"cases: {report['cases']}")
    for key, value in report["parser_accuracy"].items():
        print(f"parser {key:<13} {value}")
    for key, value in report["gates"].items():
        print(f"gate   {key:<13} {value}")
    for alert in report["alerts"]:
        print(f"alert  {alert['scenario']:<16} expected {alert['expected']:<6} got {alert['got']}")
    print("PASS" if report["passed"] else "FAIL")
    sys.exit(0 if report["passed"] else 1)
