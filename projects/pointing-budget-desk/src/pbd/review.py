"""Technical interchange note for a proposed interface change."""

from . import model, requirements


def _failing(rows: list[dict]) -> list[str]:
    return [f"{r['id']} {r['text']}: {r['value']} {r['unit']} against {r['limit']} {r['unit']}".replace("  ", " ")
            for r in rows if r["status"] == "FAIL" and "value" in r]


def note(design: dict, icd: dict, range_km: float, speed_ms: float, hil: bool) -> str:
    base_design = model.default_design()
    changes = [p for p in model.ICD if icd[p["key"]] != p["baseline"]]
    now = requirements.check(design, icd, range_km, speed_ms, hil)
    before = requirements.check(base_design, icd, range_km, speed_ms, hil)
    budget = model.pointing_budget(design, icd, range_km, speed_ms, hil)
    res, res0 = model.mass_power(design), model.mass_power(base_design)
    swaps = [f"{o['label']}: {o['choices'][o['default']]['label']} -> {o['choices'][design[k]]['label']}"
             for k, o in model.OPTIONS.items() if design[k] != o["default"]]
    open_items = _failing(now)
    if not open_items:
        verdict = "ACCEPT with the design changes below" if swaps else "ACCEPT with no design change"
    else:
        verdict = "DO NOT ACCEPT yet: requirements stay open"
    lines = [
        "Technical interchange note: payload to bus and GNC interface",
        f"Case: range {range_km:g} km, crossing speed {speed_ms:g} m/s, "
        f"{'with hardware-in-the-loop measurements' if hil else 'analysis only'}",
        "", f"Recommendation: {verdict}", "", "Interface changes against the baseline:",
        *([f"- {p['id']} {p['name']}: {p['baseline']:g} -> {icd[p['key']]:g} {p['unit']} (owner: {p['owner']})" for p in changes]
          or ["- none"]),
        "", "Requirements failing with the baseline payload design:", *([f"- {x}" for x in _failing(before)] or ["- none"]),
        "", "Payload design changes:", *([f"- {x}" for x in swaps] or ["- none"]),
        f"- Mass {res0['mass_kg']} -> {res['mass_kg']} kg (allocation {icd['mass_kg']:g}), "
        f"power {res0['power_w']} -> {res['power_w']} W (available {icd['power_w']:g})",
        "", f"Pointing, 3 sigma: {budget['total_3s']:.1f} urad against {budget['allowed']:.1f} urad "
        f"(margin {budget['margin']:.1f})",
        "", "Open items:", *([f"- {x}" for x in open_items] or ["- none"]),
    ]
    return "\n".join(lines) + "\n"
