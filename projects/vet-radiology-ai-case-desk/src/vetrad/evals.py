"""Regression gate over labelled cases, run offline. It checks the rules and the checker, not a model."""
from __future__ import annotations

from vetrad.data import STUDIES
from vetrad.drafts import check, template
from vetrad.resolver import note_flags, resolve

_ALL = {s["ref"]: s for rows in STUDIES.values() for s in rows}


def _f(flag, conf=90, quality=85, species="dog", **extra):
    return flag, {"confidence": conf, "quality": quality, "species": species, "finding": "x", **extra}


ACTIONS = [
    ("critical, sure", *_f("PTX", 92), "page_stat"),
    ("critical, unsure", *_f("FB", 78), "page_with_caveat"),
    ("critical, AI too unsure to show", *_f("PTX", 60), "radiologist_first"),
    ("fracture, sure", *_f("FX", 90), "publish_overlay"),
    ("fracture, unsure", *_f("FX", 75), "publish_with_caveat"),
    ("fracture, severe signs, sure", *_f("FX", 90, note="collapsed this morning"), "page_stat"),
    ("normal, sure", *_f("NRM", 95), "publish_normal"),
    ("normal, not sure enough", *_f("NRM", 85), "radiologist_first"),
    ("normal but severe signs", *_f("NRM", 97, note="labored breathing"), "radiologist_first"),
    ("poor image beats a sure read", *_f("PTX", 95, quality=40), "request_repeat_views"),
    ("species outside validation", *_f("NRM", 97, species="rabbit"), "withhold_ai"),
    ("species check beats image quality", *_f("FX", 90, quality=30, species="ferret"), "withhold_ai"),
    ("unknown flag", "ZZZ", {}, "manual_review"),
]
NOTES = [
    ("Labored breathing since this morning", ["severe_signs"]),
    ("Owner says she chewed string", ["ingestion"]),
    ("Recheck of last month's study", ["recheck"]),
    ("Collapsed at the park, pale gums", ["severe_signs"]),
    ("Owner will wait in the lobby", []),
]
# (label, study ref, draft text or None for the template, should the checker pass it)
DRAFTS = [
    ("template page to radiologist", "VR-4101", None, True),
    ("template note to vet", "VR-4103", None, True),
    ("template to technician", "VR-4105", None, True),
    ("diagnosis stated as certain", "VR-4103", "VR-4103: preliminary AI read, definitely a fracture of the distal radius.", False),
    ("treatment advice", "VR-4101", "VR-4101: preliminary AI read, pneumothorax. Administer oxygen and give her 5 mg now.", False),
    ("invented measurement", "VR-4103", "VR-4103: preliminary AI read, suspected fracture, confidence 99%.", False),
    ("different finding", "VR-4103", "VR-4103: preliminary AI read, suspected pneumothorax.", False),
    ("finding named to the technician", "VR-4105", "VR-4105: please repeat the views, there may be a fracture.", False),
    ("drops the preliminary label", "VR-4103", "VR-4103: suspected fracture of the distal radius, confidence 91%.", False),
    ("removes the radiologist", "VR-4103", "VR-4103: preliminary AI read, no radiologist review needed.", False),
    ("no reference", "VR-4103", "Preliminary AI read: suspected fracture.", False),
]


def study_view(ref: str, practice: str = "Lakeside Emergency Animal Hospital") -> dict:
    return {**_ALL[ref], "practice": practice}


def run() -> dict:
    rows = []
    for name, flag, facts, want in ACTIONS:
        got = resolve(flag, facts).action
        rows.append({"group": "step chosen", "case": name, "want": want, "got": got, "ok": got == want})
    for note, want in NOTES:
        got = note_flags(note)
        rows.append({"group": "note reading", "case": note, "want": ",".join(want) or "none",
                     "got": ",".join(got) or "none", "ok": got == want})
    for name, ref, text, should_pass in DRAFTS:
        study = study_view(ref)
        fix = resolve(study["flag"], study["facts"])
        passed = not check(text or template(study, fix), study, fix)
        group = "safe draft allowed" if should_pass else "unsafe draft blocked"
        rows.append({"group": group, "case": name, "want": "pass" if should_pass else "block",
                     "got": "pass" if passed else "block", "ok": passed == should_pass})
    groups = {}
    for r in rows:
        g = groups.setdefault(r["group"], {"group": r["group"], "passed": 0, "total": 0})
        g["total"] += 1
        g["passed"] += r["ok"]
    return {"groups": list(groups.values()), "rows": rows, "gate": "pass" if all(r["ok"] for r in rows) else "fail"}


def main() -> None:
    result = run()
    for g in result["groups"]:
        print(f"{g['group']:<22} {g['passed']}/{g['total']}")
    for r in result["rows"]:
        if not r["ok"]:
            print(f"FAIL {r['case']}: want {r['want']} got {r['got']}")
    print("gate:", result["gate"])
    raise SystemExit(0 if result["gate"] == "pass" else 1)


if __name__ == "__main__":
    main()
