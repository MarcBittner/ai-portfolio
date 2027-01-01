"""Which cabinets hold the second washer: by what was built in, not by date."""


def washer(rec):
    """Serial -> "built" (certain), "may" (mixed work order, nobody noted which) or "kit"."""
    hits = {}
    for serial, cab in rec.cabinets.items():
        if serial in rec.scans:
            roles = {rec.scans[serial][0]}
        else:
            roles = {role for role, _ in rec.issued.get(cab["Work Order"], [])}
        if roles == {"second"}:
            hits[serial] = "built"
        elif "second" in roles:
            hits[serial] = "may"
    for spare in rec.spares:
        if spare["role"] == "second" and hits.get(spare["Serial Number"]) != "built":
            hits[spare["Serial Number"]] = "kit"
    return hits


def station(rec, number="3"):
    return {s: "built" for s, cab in rec.cabinets.items() if cab["Station"] == number}


def by_date(rec, reported):
    """What a cut at the first build day with the second washer would have got wrong."""
    hits = washer(rec)
    first_day = min(rec.cabinets[s]["Build Date"] for s, how in hits.items() if how != "kit")
    dated = {s for s, cab in rec.cabinets.items() if cab["Build Date"] >= first_day} - {reported}
    certain = {s for s, how in hits.items() if how != "may"} - {reported}
    may = {s for s, how in hits.items() if how == "may"}
    return {"opened_for_nothing": len(dated - certain - may), "missed": len(certain - dated)}
