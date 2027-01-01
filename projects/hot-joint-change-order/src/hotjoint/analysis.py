"""From one field report to the list of cabinets."""

from . import suspects, trace

STATUS = {"customer": "at a customer", "ready": "ready to ship", "building": "being built"}


def run(rec):
    reported = rec.report["Serial Number"]
    groups, set_aside = suspects.four_groups(rec, reported)
    verdict = suspects.decide(groups)
    hits = {}
    if verdict in ("washer", "both"):
        hits = trace.washer(rec)
    if verdict in ("tool", "both"):
        hits = trace.station(rec) | hits
    hits.pop(reported, None)
    counts = dict.fromkeys(("customer", "ready", "building", "kit", "may"), 0)
    for serial, how in hits.items():
        counts[how if how in ("kit", "may") else rec.cabinets[serial]["Status"]] += 1
    counts["certain"] = len(hits) - counts["may"]
    return {
        "records": rec,
        "reported": reported,
        "verdict": verdict,
        "groups": groups,
        "comparisons": suspects.comparisons(groups),
        "set_aside": set_aside,
        "hits": hits,
        "counts": counts,
        "by_date": trace.by_date(rec, reported) if verdict == "washer" else None,
        "next_checks": suspects.next_checks(rec, groups, reported) if verdict == "untold" else [],
    }


def sentence(result):
    c = result["counts"]
    if result["verdict"] == "untold":
        return "Not yet: the records cannot tell the washer from the tool at station 3."
    if result["verdict"] != "washer":
        return f"The records point to {result['verdict']}: {c['certain']} other cabinets to look at."
    return (f"Same spring washer in {c['certain']} other cabinets: {c['customer']} at customers, "
            f"{c['ready']} ready to ship, {c['building']} being built, {c['kit']} repaired with spare kits.")


def steps(result, serial):
    """The way from the field report to one cabinet."""
    rec = result["records"]
    cab, how = rec.cabinets[serial], result["hits"].get(serial)
    report = rec.report
    found = (f"Cabinet {result['reported']}: one bolted joint "
             f"{float(report['Above Neighbors C']):.0f} °C hotter than its neighbors.")
    out = [("Field report", found),
           ("Joint", "The same bolted joint, with one spring washer under each bolt.")]
    if how == "kit":
        kit = next(s for s in rec.spares if s["Serial Number"] == serial and s["role"] == "second")
        out += [("Washer batch", f"Batch {kit['Lot']} of the second washer."),
                ("Spare kit", (f"Sent on order {kit['Sales Order']}, {kit['Ship Date']}, into a cabinet "
                               f"built {cab['Build Date']}."))]
    else:
        lots = rec.issued[cab["Work Order"]]
        if serial in rec.scans:
            lots = [rec.scans[serial]]
        batches = " and ".join(f"{lot} ({role} washer)" for role, lot in lots)
        out += [("Washer batch", batches + "."),
                ("Work order", f"{cab['Work Order']}, station {cab['Station']}, built {cab['Build Date']}."
                 + (" It took both washers and nobody noted which cabinet got which."
                    if how == "may" else ""))]
    good = suspects.usable(rec, serial)
    if good:
        _, load, above = good[-1]
        check = f"Heat check at {load} % load: {'hot' if suspects.is_hot(load, above) else 'not hot'}."
    elif serial in rec.readings:
        check = "Heat check with too little load to tell."
    else:
        check = "No heat check yet."
    out.append(("Now", f"{STATUS[cab['Status']].capitalize()}. {check}"))
    return [{"title": t, "text": x} for t, x in out]
