"""Invented sample packages."""

ENGINEERS = [
    {"id": "rios", "name": "D. Rios", "hours": 32, "skills": ["Data center fit-out", "Structured cabling"]},
    {"id": "okafor", "name": "N. Okafor", "hours": 32, "skills": ["Outside plant fiber", "Data center fit-out"]},
    {"id": "lind", "name": "S. Lind", "hours": 24, "skills": ["Wireless", "Structured cabling"]},
]


def _package(**kw):
    base = {"released": False, "second_review": "", "open_rfi": "", "redline": "", "redline_done": True,
            "submittal": "", "submittal_ok": True, "drawing_rev": "C", "bom_rev": "C", "hyperscale": False}
    return {**base, **kw}


PACKAGES = [
    _package(id="PKG-101", name="Data hall B fiber backbone", discipline="Data center fit-out", hyperscale=True,
             due_days=3, hours=22, engineer="rios", drawing_rev="D", bom_rev="C",
             route_ft=1850, bom_ft=1850, conduit_id_in=3.068, cables=3, cable_od_in=1.15,
             fiber_km=0.56, splices=4, connector_pairs=4, budget_db=4.2,
             open_rfi="Riser sleeve size at grid line 7 is not shown on the structural set.",
             redline="Field walk moved the tray drop from row 4 to row 6.", redline_done=False),
    _package(id="PKG-102", name="Campus outside plant duct bank", discipline="Outside plant fiber",
             due_days=6, hours=18, engineer="rios", route_ft=4600, bom_ft=4700, conduit_id_in=4.026,
             cables=2, cable_od_in=0.95, fiber_km=1.44, splices=6, connector_pairs=2, budget_db=5.0,
             submittal="Handhole and pull box product data", submittal_ok=False),
    _package(id="PKG-103", name="Office floor cabling refresh", discipline="Structured cabling",
             due_days=9, hours=10, engineer="lind", route_ft=900, bom_ft=1000, conduit_id_in=4.026,
             cables=2, cable_od_in=0.8, fiber_km=0.3, splices=2, connector_pairs=2, budget_db=3.0),
    _package(id="PKG-104", name="Rooftop antenna system feed", discipline="Wireless", due_days=12, hours=14,
             engineer="rios", route_ft=620, bom_ft=690, conduit_id_in=2.067, cables=2, cable_od_in=0.7,
             fiber_km=0.21, splices=2, connector_pairs=2, budget_db=3.0),
]
