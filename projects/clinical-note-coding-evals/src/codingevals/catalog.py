"""Procedure codes the demo knows. Fees are fictional round numbers used only to weigh revenue and risk."""
from __future__ import annotations

SLICES = ["diagnostic", "preventive-perio", "restorative", "endo-surgery"]

CODES: dict[str, dict] = {
    "D0120": {"name": "periodic oral evaluation", "slice": "diagnostic", "fee": 52},
    "D0140": {"name": "limited problem-focused evaluation", "slice": "diagnostic", "fee": 68},
    "D0150": {"name": "comprehensive evaluation, new patient", "slice": "diagnostic", "fee": 95},
    "D0210": {"name": "full-mouth radiographic series", "slice": "diagnostic", "fee": 140},
    "D0274": {"name": "four bitewing radiographs", "slice": "diagnostic", "fee": 62},
    "D1110": {"name": "adult prophylaxis", "slice": "preventive-perio", "fee": 115},
    "D1206": {"name": "topical fluoride varnish", "slice": "preventive-perio", "fee": 38},
    "D4341": {"name": "scaling and root planing, 4+ teeth in a quadrant", "slice": "preventive-perio", "fee": 245},
    "D4342": {"name": "scaling and root planing, 1-3 teeth in a quadrant", "slice": "preventive-perio", "fee": 175},
    "D2391": {"name": "posterior composite, one surface", "slice": "restorative", "fee": 190},
    "D2392": {"name": "posterior composite, two surfaces", "slice": "restorative", "fee": 245},
    "D2393": {"name": "posterior composite, three surfaces", "slice": "restorative", "fee": 300},
    "D2740": {"name": "porcelain crown", "slice": "restorative", "fee": 1150},
    "D3330": {"name": "molar root canal therapy", "slice": "endo-surgery", "fee": 1050},
    "D7140": {"name": "simple extraction", "slice": "endo-surgery", "fee": 185},
    "D7210": {"name": "surgical extraction", "slice": "endo-surgery", "fee": 320},
    "D9110": {"name": "palliative treatment of dental pain", "slice": "endo-surgery", "fee": 95},
}

EXCLUSIVE = [
    ({"D0120", "D0140", "D0150"}, "one evaluation per visit"),
    ({"D1110", "D4341", "D4342"}, "prophylaxis and root planing are not billed together"),
    ({"D4341", "D4342"}, "one root-planing code per quadrant"),
    ({"D2391", "D2392", "D2393"}, "one composite code per tooth"),
    ({"D7140", "D7210"}, "one extraction code per tooth"),
    ({"D0210", "D0274"}, "full-mouth series already includes bitewings"),
]
