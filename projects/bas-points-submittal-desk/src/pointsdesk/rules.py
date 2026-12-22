import csv
import io
import math

from . import data

SPARE = 0.15
MAX_TURNDOWN = 3.0


def object_name(eq_id, tag):
    return f"DHA.{eq_id}.{tag}"


def io_count(points):
    kinds = [p["kind"] for p in points]
    return {"ui": kinds.count("AI") + kinds.count("BI"), "ao": kinds.count("AO"), "bo": kinds.count("BO")}


def fit(eq, controller):
    used = io_count(eq["points"])
    protocols = sorted({p["protocol"] for p in eq["points"] if p["protocol"]})
    rows, problems = [], []
    for key, label in (("ui", "Universal inputs"), ("ao", "Analog outputs"), ("bo", "Relay outputs")):
        with_spare = math.ceil(used[key] * (1 + SPARE))
        ok = with_spare <= controller[key]
        rows.append({"label": label, "used": used[key], "with_spare": with_spare, "capacity": controller[key], "ok": ok})
        if not ok:
            problems.append(f"{label}: needs {with_spare} with spare, has {controller[key]}")
    missing = [p for p in protocols if p not in controller["protocols"]]
    if missing:
        problems.append("Cannot talk " + ", ".join(missing))
    return {"model": controller["model"], "rows": rows, "protocols": protocols, "problems": problems,
            "ok": not problems}


def smallest_fit(eq):
    fitting = [c for c in data.CONTROLLERS if fit(eq, c)["ok"]]
    if not fitting:
        return None
    return min(fitting, key=lambda c: (c["ui"] + c["ao"] + c["bo"], len(c["protocols"])))["model"]


def _num(value):
    return f"{value:g}"


def review_point(point, device):
    """Findings for one scheduled point against what the vendor submitted. Each is (severity, text, comment)."""
    tag = point["tag"]
    if device is None:
        return [("reject", "Nothing submitted for this point.",
                 f"Submit product data for {tag} ({point['name']}), required by sequence clause {point['clause']}.")]
    if point["kind"] == "NET":
        if point["protocol"] not in device["protocols"]:
            offered = ", ".join(device["protocols"]) or "none"
            return [("reject", f"Schedule needs {point['protocol']}; device offers {offered}.",
                     f"{tag}: provide {point['protocol']} on {device['part']}, or request a change to the schedule.")]
        return []
    found = []
    if device["signal"] != point["signal"]:
        found.append(("reject", f"Signal is {device['signal']}; schedule and controller input expect {point['signal']}.",
                      f"{tag}: furnish {point['signal']} output in place of {device['signal']}."))
    if point["need"]:
        lo, hi, unit = point["need"]
        d_lo, d_hi = device["span"]
        design = f"{_num(lo)} to {_num(hi)} {unit}"
        offered = f"Range {_num(d_lo)} to {_num(d_hi)} {unit}"
        if d_lo > lo or d_hi < hi:
            text = f"{offered} does not cover the design {design}."
            found.append(("reject", text, f"{tag}: furnish a range covering {design}."))
        # Thermistors have a fixed resistance curve, so a wide rated range costs no resolution.
        elif point["signal"] != data.RTD and (d_hi - d_lo) > MAX_TURNDOWN * (hi - lo):
            text = f"{offered} is far wider than the design {design}; readings will be coarse."
            found.append(("note", text, f"{tag}: furnish a range close to {design}."))
    return found


def review(eq, rev):
    devices = data.submitted(eq["id"], rev)
    lines, findings = [], []
    for point in eq["points"]:
        device = devices.get(point["tag"])
        found = review_point(point, device)
        lines.append({"tag": point["tag"], "name": point["name"], "part": device["part"] if device else None,
                      "status": "ok" if not found else found[0][0]})
        findings += [{"tag": point["tag"], "severity": s, "finding": f, "comment": c, "clause": point["clause"]}
                     for s, f, c in found]
    if any(f["severity"] == "reject" for f in findings):
        disposition = "Revise and resubmit"
    elif findings:
        disposition = "Approved as noted"
    else:
        disposition = "Approved"
    return {"revision": rev, "lines": lines, "findings": findings, "disposition": disposition}


def _csv(header, rows):
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(header)
    writer.writerows(rows)
    return buf.getvalue()


def points_csv(results):
    rows = []
    for eq in data.EQUIPMENT:
        for p in eq["points"]:
            r = results.get((eq["id"], p["tag"]), {})
            need = "{:g} to {:g} {}".format(*p["need"]) if p["need"] else ""
            rows.append([object_name(eq["id"], p["tag"]), p["name"], p["kind"], p["protocol"] or p["signal"], need,
                         p["clause"], r.get("result", "Not tested"), r.get("note", "")])
    return _csv(["Object name", "Description", "Type", "Signal or protocol", "Range", "Sequence clause",
                 "Checkout", "Note"], rows)


def comments_csv(eq, rev):
    return _csv(["Point", "Severity", "Sequence clause", "Review comment"],
                [[object_name(eq["id"], f["tag"]), f["severity"], f["clause"], f["comment"]]
                 for f in review(eq, rev)["findings"]])


def progress(results):
    rows, punch = [], []
    for eq in data.EQUIPMENT:
        got = [(p, results.get((eq["id"], p["tag"]))) for p in eq["points"]]
        passed = sum(1 for _, r in got if r and r["result"] == "Pass")
        tested = sum(1 for _, r in got if r)
        rows.append({"id": eq["id"], "total": len(got), "tested": tested, "passed": passed})
        punch += [{"equipment": eq["id"], "tag": p["tag"], "name": p["name"], "note": r["note"]}
                  for p, r in got if r and r["result"] == "Fail"]
    total = sum(r["total"] for r in rows)
    passed = sum(r["passed"] for r in rows)
    text = [f"Checkout progress: {passed} of {total} points passed, {len(punch)} punch list item(s) open."]
    text += [f"{r['id']}: {r['passed']} passed, {r['tested'] - r['passed']} failed, "
             f"{r['total'] - r['tested']} not tested." for r in rows]
    text += [f"Open: {object_name(i['equipment'], i['tag'])}: {i['note']}" for i in punch]
    return {"rows": rows, "punch": punch, "total": total, "passed": passed, "text": "\n".join(text),
            "ready_for_acceptance": passed == total}
