"""Twenty made-up labelled notes, and the gate a reader must pass before it replaces the one in use."""

from .reader import FIELDS, read_rules

_STYLES = [
    ("labelled", "Member ID: {m}\nCPT: 73721\nDx {d}\nPhysical therapy: {w} weeks.\nX-ray: done 11/02.\n"
                 "Exam: McMurray positive."),
    ("sentences", "Member ID: {m}\nCPT 73721, {d}.\nShe completed {w} weeks of physical therapy.\n"
                  "Radiographs from 10/14 are unremarkable.\nKnee locking reported."),
    ("trap", "Member #: {m}\nCPT: 73721\nDx {d}\nPain began {w} weeks ago. No physical therapy yet.\n"
             "No locking or instability."),
    ("short", "Member ID: {m}\nCPT: 73721. {d}. {w} weeks of PT done.\nX-ray shows mild narrowing.\n"
              "McMurray test positive."),
]


def cases() -> list[dict]:
    out = []
    for i in range(20):
        style, template = _STYLES[i % 4]
        m, d, w = f"RVB-{410000 + i * 37}", ["M23.221", "M17.11", "S83.242A", "M25.561"][i % 4], 6 + i % 5
        truth = {"member_id": m, "cpt": "73721", "icd10": d, "therapy_weeks": str(w), "xray": "yes", "exam": "yes"}
        if style == "trap":
            truth.update(therapy_weeks="", xray="", exam="")
        out.append({"style": style, "note": template.format(m=m, d=d, w=w), "truth": truth})
    return out


def evaluate(version: str) -> dict:
    right = {f: 0 for f in FIELDS}
    wrong = []
    found = expected = 0
    data = cases()
    for n, case in enumerate(data, 1):
        got = read_rules(case["note"], version)
        for f in FIELDS:
            value, truth = got[f]["value"], case["truth"][f]
            ok = bool(value) == bool(truth) and (truth in ("", "yes") or value == truth)
            right[f] += ok
            expected += bool(truth)
            found += bool(truth) and ok
            if value and not ok:
                wrong.append({"case": n, "field": FIELDS[f], "got": value[:60]})
    recall = round(100 * found / expected)
    return {"version": version, "cases": len(data), "recall": recall, "wrong": wrong,
            "fields": [{"field": FIELDS[f], "right": right[f]} for f in FIELDS],
            "go": not wrong and recall >= 90}
