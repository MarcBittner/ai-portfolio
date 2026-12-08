from .data import WORKSPACES
from .decide import analyze

for w in WORKSPACES.values():
    a = analyze(w["brief"])
    p = a["plan"]
    print(f"{w['client']}: {len(a['adrs'])} decisions, {len(a['risks'])} risks, "
          f"{p['effort_after_cuts']:g}/{p['capacity_eng_weeks']:g} engineer-weeks, deferred {[d['item'] for d in p['deferred']]}")
