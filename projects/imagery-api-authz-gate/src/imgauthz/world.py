"""Invented customers, imagery records and the people who call the API."""
import copy

_DB = {
    "scenes": {
        "sc_harbor": {"id": "sc_harbor", "area": "Port of Tessaly", "resolution_m": 0.5, "licensed_to": ["atlas-ag"]},
        "sc_wheat": {"id": "sc_wheat", "area": "North wheat belt", "resolution_m": 3.0, "licensed_to": ["borealis"]},
    },
    "orders": {"ord_41": {"id": "ord_41", "org": "atlas-ag", "scenes": ["sc_harbor"], "area_of_interest": "Port of Tessaly", "price": 1800, "status": "queued"}},
    "deliveries": {"dlv_7": {"id": "dlv_7", "org": "atlas-ag", "url": "https://storage.atlas-ag.example/imagery", "signed": True}},
}


def fresh_db():
    return copy.deepcopy(_DB)


CALLERS = {
    "ava": {"org": "atlas-ag", "role": "admin", "label": "admin at Atlas Ag, who licensed the harbor scene"},
    "ben": {"org": "atlas-ag", "role": "viewer", "label": "read-only viewer at Atlas Ag"},
    "cho": {"org": "borealis", "role": "admin", "label": "admin at Borealis, a different customer"},
    "sam": {"org": "borealis", "role": "support", "label": "Borealis user holding a customer-assigned “support” role"},
    "ops": {"org": "internal", "role": "staff-support", "label": "the imagery company's own support staff"},
}
