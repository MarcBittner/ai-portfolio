from hands.world import LEAD_DAYS, NEW_SERVERS, RACKS, SERVERS, SITES, SPARES, TICKETS

VOLTS = 230
MAX_LOAD = 0.8
KINDS = {"replace": "Replace a failed part", "install": "Rack a new server", "remove": "Decommission a server"}


class BadJob(ValueError):
    pass


def _server(asset):
    for s in SERVERS:
        if s["asset"] == asset:
            return s
    raise BadJob(f"asset: no server called {asset!r}")


def rack_amps(rack, extra_watts=0):
    watts = sum(s["watts"] for s in SERVERS if s["rack"] == rack) + extra_watts
    return watts / VOLTS


def _minutes(hhmm):
    try:
        h, m = hhmm.split(":")
        h, m = int(h), int(m)
    except ValueError:
        raise BadJob("start: use a time such as 18:30") from None
    if not (0 <= h < 24 and 0 <= m < 60):
        raise BadJob("start: use a time such as 18:30")
    return h * 60 + m


def _clock(check, site, start, hours):
    opens, closes = _minutes(site["open"]), _minutes(site["close"])
    a, b = _minutes(start), _minutes(start) + hours * 60
    clash = any(a < closes + d and b > opens + d for d in (0, 1440))
    check("Outside trading hours", not clash, f"{start} for {hours} h local; the market here trades {site['open']} to {site['close']}", "start after the close")


def plan(job):
    kind, start = job["kind"], job["start"]
    if kind not in KINDS:
        raise BadJob("kind: replace, install or remove")
    checks = []

    def check(name, ok, detail, fix=""):
        checks.append({"name": name, "ok": bool(ok), "detail": detail, "fix": "" if ok else fix})

    if kind == "install":
        model = NEW_SERVERS.get(job.get("model"))
        rack_id = job.get("rack")
        rack = RACKS.get(rack_id)
        u = job.get("u")
        if not model:
            raise BadJob("model: pick one of " + ", ".join(NEW_SERVERS))
        if not rack:
            raise BadJob("rack: pick one of " + ", ".join(RACKS))
        if u is None:
            raise BadJob("u: give the lowest rack unit, 1 to 42")
        site_id, top = rack["site"], u + model["height"] - 1
        used = [s["asset"] for s in SERVERS if s["rack"] == rack_id and u <= s["u"] + s["height"] - 1 and s["u"] <= top]
        check("Rack space", top <= rack["units"] and not used, f"U{u} to U{top} in {rack_id}" + (f" is taken by {', '.join(used)}" if used else ""), "choose free units")
        amps, limit = rack_amps(rack_id, model["watts"]), rack["amps"] * MAX_LOAD
        check("Power with one feed lost", amps <= limit, f"{amps:.1f} A on the remaining feed, limit {limit:.1f} A (80 % of a {rack['amps']} A breaker)", "choose another rack")
        hours, asset, serial = 3, job.get("model"), model["serial"]
        target = {"rack": rack_id, "u": u, "serial_in": serial, "serial_out": None}
        what = f"Rack a {model['label']} in {rack_id} U{u}"
        steps = [
            ("Confirm the delivery label reads " + serial + " before unpacking.", "photo of the label"),
            (f"Fit rails at U{u} to U{top} in {rack_id}. Stop if anything is already there.", "photo of the empty units"),
            ("Slide in the server, then plug PSU 1 into feed A and PSU 2 into feed B.", "photo of both power cords"),
            ("Connect the network and management cables, power on, check link lights.", "photo of the link lights"),
        ]
    else:
        s = _server(job.get("asset"))
        rack_id, site_id, asset = s["rack"], RACKS[s["rack"]]["site"], s["asset"]
        where = f"{rack_id} U{s['u']}, serial {s['serial']}"
        if kind == "remove":
            check("Carries no live work", not s["in_service"], f"{asset} is {s['role']}" + (" and is in service" if s["in_service"] else ""), "move its work first, then decommission")
            hours = 2
            target = {"rack": rack_id, "u": s["u"], "serial_in": None, "serial_out": s["serial"]}
            what = f"Decommission {asset} ({where})"
            steps = [
                (f"Find {where}. Stop if the serial differs.", "photo of the serial label"),
                ("Unplug network cables, then both power cords.", "photo of the empty ports"),
                ("Remove the server, box it and label it with the serial.", "photo of the labelled box"),
            ]
        else:
            part = job.get("part")
            if part not in LEAD_DAYS:
                raise BadJob("part: PSU, NIC or SSD")
            stock = SPARES[site_id][part]
            check("Spare on site", stock, f"{len(stock)} {part} spare(s) at {SITES[site_id]['name']}", f"order one, about {LEAD_DAYS[part]} days")
            hot = part == "PSU"
            check("Safe for the live role", hot or not s["in_service"], f"{asset} is {s['role']}; a {part} " + ("swaps while running" if hot else "needs the server powered off"), "fail over to the standby first")
            spare = stock[0] if stock else None
            hours = 1
            target = {"rack": rack_id, "u": s["u"], "serial_in": spare, "serial_out": None}
            what = f"Replace the {part} in {asset} ({where})"
            steps = [
                (f"Find {where}. Stop if the serial differs.", "photo of the serial label"),
                (("Leave the server running. Pull only the PSU with the amber light." if hot else f"Power off {asset}, then remove the failed {part}."), "photo of the removed part"),
                (f"Fit spare {spare or '(not in stock yet)'} and check its light is green.", "photo of the fitted part"),
            ]
    site = SITES[site_id]
    _clock(check, site, start, hours)
    ok = all(c["ok"] for c in checks)
    return {
        "ok": ok,
        "what": what,
        "site": site["name"],
        "provider": site["provider"],
        "asset": asset,
        "hours": hours,
        "target": target,
        "checks": checks,
        "steps": [{"n": i + 1, "do": d, "send_back": e} for i, (d, e) in enumerate(steps)] if ok else [],
    }


def verify(job, report):
    order = plan(job)
    if not order["ok"]:
        raise BadJob("job: it is blocked, so there is no work order to close")
    t = order["target"]

    def norm(v):
        return str(v or "").strip().upper()

    lines = []

    def line(name, expected, got):
        lines.append({"name": name, "expected": expected, "got": got or "nothing", "ok": norm(got) == norm(expected)})

    line("Rack", t["rack"], report.get("rack"))
    line("Lowest unit", str(t["u"]), str(report.get("u") or ""))
    if t["serial_out"]:
        line("Serial removed", t["serial_out"], report.get("serial_out"))
    if t["serial_in"]:
        line("Serial fitted", t["serial_in"], report.get("serial_in"))
    if job["kind"] != "remove":
        line("Status light", "green", report.get("light"))
    photos, need = report.get("photos") or 0, len(order["steps"])
    lines.append({"name": "Photos", "expected": str(need), "got": str(photos), "ok": photos >= need})
    closed = all(x["ok"] for x in lines)
    wrong = [f"{x['name'].lower()} (expected {x['expected']}, got {x['got']})" for x in lines if not x["ok"]]
    reply = (
        f"Closed. Inventory updated for {order['what']}."
        if closed
        else f"Not closed. {order['provider']}, please check on site and resend: " + "; ".join(wrong) + "."
    )
    return {"closed": closed, "lines": lines, "reply": reply}


def providers(sla_minutes):
    out = []
    for name, tickets in TICKETS.items():
        late = [m for m, _ in tickets if m > sla_minutes]
        redo = sum(r for _, r in tickets)
        met = 100 * (len(tickets) - len(late)) / len(tickets)
        out.append({
            "provider": name,
            "tickets": len(tickets),
            "met_percent": round(met),
            "late": len(late),
            "worst_minutes": max(m for m, _ in tickets),
            "redone": redo,
            "escalate": met < 90,
        })
    return out
