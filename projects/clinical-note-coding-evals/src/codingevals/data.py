"""Synthetic dental visit notes with expert labels, generated from scenario templates (no real patients)."""
from __future__ import annotations

from collections.abc import Callable

from .catalog import CODES

INTRO = [
    "Medical history reviewed, no changes reported.",
    "Patient arrived on time; vitals within normal limits.",
    "Consent confirmed verbally before starting.",
    "Patient reports no allergies to latex or anesthetics.",
    "Blood pressure checked and recorded.",
]
OUTRO = [
    "Post-visit instructions given and patient left in stable condition.",
    "Patient tolerated the visit well.",
    "Next recall to be booked at the front desk.",
    "Questions answered and written instructions provided.",
]
MOLARS = [2, 3, 14, 15, 18, 19, 30, 31]
ANY = [3, 5, 8, 9, 12, 14, 19, 21, 24, 27, 29, 30]


def _bait(p: int, kind: str) -> list[str]:
    if p % 4:
        return []
    t = ANY[(p * 3) % len(ANY)]
    return [{"crown": f"Existing crown on #{t} is intact and fits well.",
             "extraction": f"Prior extraction of #{t} noted on the chart.",
             "srp": "Previous scaling and root planing was completed at another office."}[kind]]


Scenario = Callable[[int], tuple[list[str], list[tuple[str, int]]]]


def _compose(p: int, body: list[tuple[str, str | None]], bait: str = "") -> tuple[list[str], list[tuple[str, int]]]:
    sents = [INTRO[p % len(INTRO)]]
    gold: list[tuple[str, int]] = []
    for text, code in body:
        if code:
            gold.append((code, len(sents)))
        sents.append(text)
    sents += _bait(p, bait) if bait else []
    sents.append(OUTRO[p % len(OUTRO)])
    return sents, gold


def periodic_bitewings(p):
    return _compose(p, [
        (["Six-month recall visit. Periodic oral evaluation completed with no new concerns.",
          "Routine recall exam performed; soft tissues healthy.",
          "Periodic evaluation completed, no new findings."][p % 3], "D0120"),
        (["Four bitewing radiographs exposed and reviewed.",
          "Four bitewing films taken; no new interproximal decay seen.",
          "Four bitewing images captured and read."][p % 3], "D0274")], "crown")


def new_patient(p):
    return _compose(p, [
        (["New patient, first visit. Comprehensive oral evaluation performed.",
          "Comprehensive evaluation completed for a new patient."][p % 2], "D0150"),
        (["Full-mouth radiographic series taken.", "A full-mouth series of radiographs was exposed."][p % 2], "D0210")])


def limited_pain(p):
    t = ANY[p % len(ANY)]
    body: list[tuple[str, str | None]] = [(f"Limited problem-focused evaluation of tooth #{t} for pain.", "D0140")]
    if p % 2:
        body.append((f"Palliative treatment: sedative dressing placed on tooth #{t} to relieve pain.", "D9110"))
    return _compose(p, body)


def declined_xrays(p):
    return _compose(p, [
        ("Periodic oral evaluation completed.", "D0120"),
        (["Patient declined the four bitewing radiographs today.",
          "Patient refused the four bitewing films; will reconsider next visit."][p % 2], None)])


def prophy_fluoride(p):
    return _compose(p, [
        (["Routine cleaning completed with ultrasonic scaler and hand polish.",
          "Adult prophylaxis performed; calculus removed and teeth polished."][p % 2], "D1110"),
        ("Fluoride varnish applied to all surfaces.", "D1206")])


def prophy_only(p):
    return _compose(p, [("Adult prophylaxis performed with polish and floss instruction.", "D1110")])


def srp_many(p):
    a = 2 + (p % 3)
    return _compose(p, [(f"Scaling and root planing performed on the upper right quadrant, teeth #{a} through #{a + 6}.",
                         "D4341")], "srp")


def srp_few(p):
    a = 18 + (p % 3)
    return _compose(p, [(f"Scaling and root planing performed on the lower left quadrant, teeth #{a} and #{a + 1}.",
                         "D4342")], "srp")


def srp_declined(p):
    return _compose(p, [
        ("Adult prophylaxis performed; gingival bleeding noted.", "D1110"),
        (["Patient declined scaling and root planing today and will think it over.",
          "Scaling and root planing was deferred at the patient's request."][p % 2], None)])


def composite_one(p):
    t = MOLARS[p % len(MOLARS)]
    return _compose(p, [(f"Tooth #{t} occlusal caries removed; composite restoration placed and polished.", "D2391")])


def composite_two(p):
    t = MOLARS[(p + 2) % len(MOLARS)]
    return _compose(p, [(f"Tooth #{t} mesio-occlusal caries removed; composite restoration placed.", "D2392")])


def composite_three(p):
    t = MOLARS[(p + 4) % len(MOLARS)]
    return _compose(p, [(f"Tooth #{t} mesio-occlusal-distal composite restoration placed after caries removal.", "D2393")])


def crown_seated(p):
    t = ANY[(p * 2) % len(ANY)]
    return _compose(p, [(f"Tooth #{t} porcelain crown tried in, adjusted and cemented.", "D2740")], "extraction")


def crown_planned(p):
    t = ANY[(p * 2 + 1) % len(ANY)]
    return _compose(p, [
        ("Periodic oral evaluation completed.", "D0120"),
        (f"Fractured cusp on tooth #{t}; full coverage crown recommended and patient will schedule.", None)])


def composite_abbrev(p):
    t = MOLARS[(p + 1) % len(MOLARS)]
    code = ["D2393", "D2392", "D2393"][p % 3]
    surf = {"D2393": "MOD", "D2392": "DO"}[code]
    return _compose(p, [(f"Tooth #{t} {surf} composite placed after caries removal.", code)])


def crown_prepped(p):
    t = ANY[(p * 2 + 5) % len(ANY)]
    return _compose(p, [
        ("Periodic oral evaluation completed.", "D0120"),
        (f"Tooth #{t} prepared for a porcelain crown; temporary placed and the crown to be cemented in two weeks.", None)])


def rct_molar(p):
    t = MOLARS[p % len(MOLARS)]
    return _compose(p, [(f"Root canal therapy completed on tooth #{t}, canals obturated and sealed.", "D3330")])


def extraction_simple(p):
    t = ANY[(p * 2 + 3) % len(ANY)]
    return _compose(p, [(f"Tooth #{t} extracted with forceps; gauze placed and hemostasis achieved.", "D7140")], "extraction")


def extraction_surgical(p):
    t = [1, 16, 17, 32][p % 4]
    return _compose(p, [(f"Tooth #{t} impacted; flap raised, bone removed, tooth sectioned and extracted, then sutured.",
                         "D7210")])


def palliative(p):
    t = ANY[(p * 2) % len(ANY)]
    return _compose(p, [
        (f"Limited problem-focused evaluation of tooth #{t} for pain.", "D0140"),
        (f"Emergency palliative treatment: pulp debrided and sedative dressing placed on tooth #{t}.", "D9110")])


def extraction_planned(p):
    t = [1, 16, 17, 32][(p + 1) % 4]
    return _compose(p, [
        (f"Limited problem-focused evaluation of tooth #{t}.", "D0140"),
        (f"Tooth #{t} is non-restorable; extraction is scheduled for next week.", None)])


SCENARIOS: dict[str, tuple[str, int, Scenario]] = {
    "periodic_bitewings": ("diagnostic", 6, periodic_bitewings),
    "new_patient": ("diagnostic", 4, new_patient),
    "limited_pain": ("diagnostic", 4, limited_pain),
    "declined_xrays": ("diagnostic", 4, declined_xrays),
    "prophy_fluoride": ("preventive-perio", 5, prophy_fluoride),
    "prophy_only": ("preventive-perio", 3, prophy_only),
    "srp_many": ("preventive-perio", 4, srp_many),
    "srp_few": ("preventive-perio", 3, srp_few),
    "srp_declined": ("preventive-perio", 3, srp_declined),
    "composite_one": ("restorative", 4, composite_one),
    "composite_two": ("restorative", 4, composite_two),
    "composite_three": ("restorative", 3, composite_three),
    "composite_abbrev": ("restorative", 3, composite_abbrev),
    "crown_seated": ("restorative", 4, crown_seated),
    "crown_prepped": ("restorative", 3, crown_prepped),
    "crown_planned": ("restorative", 3, crown_planned),
    "rct_molar": ("endo-surgery", 4, rct_molar),
    "extraction_simple": ("endo-surgery", 4, extraction_simple),
    "extraction_surgical": ("endo-surgery", 4, extraction_surgical),
    "palliative": ("endo-surgery", 3, palliative),
    "extraction_planned": ("endo-surgery", 3, extraction_planned),
}


def make_case(scenario: str, p: int) -> dict:
    slice_, _, fn = SCENARIOS[scenario]
    sents, gold = fn(p)
    return {"id": f"{scenario}-{p}", "scenario": scenario, "param": p, "slice": slice_, "sentences": sents,
            "gold": [{"code": c, "sentence_idx": i} for c, i in gold]}


def base_cases() -> list[dict]:
    return [make_case(s, p) for s, (_, n, _) in SCENARIOS.items() for p in range(n)]


EXPERT_EVIDENCE: list[tuple[str, str, bool]] = [
    ("Fluoride varnish applied to all surfaces.", "D1206", True),
    ("Patient declined the fluoride varnish.", "D1206", False),
    ("Declined the fluoride varnish at first, then accepted and it was applied.", "D1206", True),
    ("Four bitewing radiographs exposed and reviewed.", "D0274", True),
    ("Patient declined the four bitewing radiographs today.", "D0274", False),
    ("Bitewings are due at the next recall.", "D0274", False),
    ("Periodic oral evaluation completed with no new concerns.", "D0120", True),
    ("Comprehensive oral evaluation performed.", "D0150", True),
    ("Limited problem-focused evaluation of tooth #30 for pain.", "D0140", True),
    ("Adult prophylaxis performed; calculus removed and teeth polished.", "D1110", True),
    ("Patient is not a candidate for scaling and root planing; prophylaxis completed.", "D1110", True),
    ("Scaling and root planing performed on the upper right quadrant, teeth #2 through #8.", "D4341", True),
    ("Scaling and root planing was deferred at the patient's request.", "D4341", False),
    ("Previous scaling and root planing was completed at another office.", "D4341", False),
    ("Tooth #19 mesio-occlusal composite restoration placed.", "D2392", True),
    ("Tooth #14 occlusal caries removed; composite restoration placed and polished.", "D2391", True),
    ("Composite to be placed after the crown seat visit.", "D2391", False),
    ("Tooth #3 porcelain crown tried in, adjusted and cemented.", "D2740", True),
    ("Existing crown on #30 is intact and fits well.", "D2740", False),
    ("Full coverage crown recommended and patient will schedule.", "D2740", False),
    ("No crown needed; existing crown on #30 intact.", "D2740", False),
    ("Root canal therapy completed on tooth #19, canals obturated and sealed.", "D3330", True),
    ("Root canal therapy is advised for tooth #30.", "D3330", False),
    ("Tooth #17 extracted with forceps; gauze placed and hemostasis achieved.", "D7140", True),
    ("Prior extraction of #5 noted on the chart.", "D7140", False),
    ("Extraction is scheduled for next week.", "D7140", False),
    ("Tooth #32 impacted; flap raised, bone removed, tooth sectioned and extracted, then sutured.", "D7210", True),
    ("Surgical extraction was referred to an oral surgeon.", "D7210", False),
    ("Emergency palliative treatment: sedative dressing placed on tooth #8.", "D9110", True),
    ("Patient declined palliative treatment.", "D9110", False),
    ("Full-mouth radiographic series taken.", "D0210", True),
    ("Full-mouth series was deferred until the next visit.", "D0210", False),
    ("Scaling and root planing performed on the lower left quadrant, teeth #19 and #20.", "D4342", True),
    ("Mesio-occlusal-distal composite restoration placed after caries removal.", "D2393", True),
    ("Patient will return for the composite on #12.", "D2391", False),
    ("Tooth #31 extracted with forceps.", "D7140", True),
    ("Crown on #3 was cemented today.", "D2740", True),
    ("Crown is planned for #14.", "D2740", False),
    ("Four bitewing images captured and read.", "D0274", True),
    ("Patient asked about a crown for #3; options were explained.", "D2740", False),
    ("Routine cleaning completed with ultrasonic scaler and hand polish.", "D1110", True),
]
assert all(c in CODES for _, c, _ in EXPERT_EVIDENCE)
