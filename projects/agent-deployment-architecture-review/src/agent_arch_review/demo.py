from .data import CUSTOMERS
from .plan import build_plan, generate

for c in CUSTOMERS.values():
    p, g = build_plan(c), generate(c)
    print(f"{c['name']}: score {p['score']} -> {g['score_after']} artefact {g['status'].upper()}")
    for t in p["tasks"][:3]:
        print(f"  [{t['severity']}] {t['title']} ({t['owner']}, {t['days']:g} d)")
    for b in g["validation"]["blockers"]:
        print(f"  BLOCKER {b['code']}: {b['cause']}")
