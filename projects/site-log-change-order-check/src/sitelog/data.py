"""Synthetic sites. Every name, quantity and price is invented."""

SITES = {
    "harbor": {
        "title": "Harbor Point, Building A",
        "blurb": "Quantities that do not match, a double entry and work nobody wrote up.",
        "change_order": """\
CHANGE ORDER CO-014 | Harbor Point, Building A
Drywall, 5/8 in | 120 sheets | 18.50
Conduit, 3/4 in EMT | 400 lf | 6.25
Concrete, 4000 psi | 32 cy | 190.00
Fire caulk at penetrations | 40 each | 22.00""",
        "daily_log": """\
03/02 Hung 64 sheets of drywall on level 2.
03/02 Pulled 180 lf of EMT in the east corridor.
03/03 Delivered 80 sheets of drywall to the loading dock.
03/03 Placed 32 cy of concrete at the equipment pad.
03/04 Hung 78 sheets of sheetrock on level 3.
03/04 Pulled 150 lf of conduit to panel B.
03/04 Pulled 150 lf of conduit to panel B.
03/05 Sealed penetrations with fire caulk on level 2, still going.
03/05 Set 60 lf of temporary guardrail at the roof edge.""",
    },
    "ridge": {
        "title": "Ridge Medical Office",
        "blurb": "A clean job: the log supports every line of the change order.",
        "change_order": """\
CHANGE ORDER CO-006 | Ridge Medical Office
Drywall, 5/8 in | 90 sheets | 18.50
Conduit, 3/4 in EMT | 250 lf | 6.25""",
        "daily_log": """\
04/10 Hung 50 sheets of drywall in exam rooms 1 to 4.
04/11 Hung 40 sheets of drywall in exam rooms 5 to 8.
04/11 Ran 250 lf of EMT above the ceiling.
04/12 Safety walk done, no open items.""",
    },
    "mill": {
        "title": "Mill Street Lofts",
        "blurb": "Field shorthand: entries that never name the material, and a unit that does not match.",
        "change_order": """\
CHANGE ORDER CO-021 | Mill Street Lofts
Drywall, 5/8 in | 60 sheets | 18.50
Concrete, 4000 psi | 18 cy | 190.00""",
        "daily_log": """\
05/06 Hung 38 sheets of drywall on floor 4.
05/07 Put up another 22 boards on the north wall.
05/07 Poured 18 yards for the stair landing.
05/08 Drywall crew moved 300 lf down the hall.""",
    },
    "depot": {
        "title": "Depot Yard Warehouse",
        "blurb": "A change order line with nothing in the log to support it.",
        "change_order": """\
CHANGE ORDER CO-003 | Depot Yard Warehouse
Rebar, #4 | 1200 lf | 1.40
Guardrail, temporary | 200 lf | 9.00
Concrete, 4000 psi | 45 cy | 190.00""",
        "daily_log": """\
06/01 Tied 1,200 lf of rebar at grid lines A to D.
06/02 Placed 30 cubic yards of concrete, slab section 1.
06/03 Rain. No pour today.""",
    },
}
