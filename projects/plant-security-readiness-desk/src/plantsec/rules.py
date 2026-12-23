"""The architecture standard, applied to one connection or to the whole plant."""

from .data import CONTROLS, EVIDENCE, MILESTONES, ROLES, ZONES

PLANT = {"mfg", "ot", "safety"}
OUTSIDE_PLANT = {"internet", "corp", "cloud", "eng"}


def check(flow):
    """Findings for one connection: the standard broken, why it matters, and the NIST SP 800-171 requirement."""
    src, dst, how, have = flow["src"], flow["dst"], flow["how"], set(flow["controls"])
    out = []

    def need(rule, why, ref, missing):
        out.append({"rule": rule, "why": why, "ref": ref, "missing": missing})

    if how == "media":
        if dst in PLANT | {"restricted"} and "media_scan" not in have:
            need("Scan media before it enters the plant or enclave",
                 "A stick carries malware past every firewall.", "3.8.7", ["media_scan"])
        if "logged" not in have:
            need("Record every transfer", "Nobody can say later what was carried in.", "3.3.1", ["logged"])
        return out

    if "restricted" in (src, dst):
        need("No network connection to the restricted enclave",
             "Any cable or radio link gives an outside attacker a route to classified material.", "3.1.3", [])
        return out
    if dst == "safety":
        need("Nothing connects into safety systems",
             "A change to a safety system can remove the protection for people and equipment.", "3.13.1", [])
        return out
    if src in {"ot", "safety"} and dst not in {"mfg", "ot"} and "one_way" not in have:
        need("Plant data leaves through a one-way gateway",
             "A two-way link lets an office compromise reach the controllers.", "3.13.1", ["one_way"])
    if src == "safety" and "one_way" not in have:
        need("Safety data leaves through a one-way gateway",
             "Safety systems must not accept anything back.", "3.13.1", ["one_way"])
    if dst in PLANT and src in OUTSIDE_PLANT | {"mfg"}:
        missing = [c for c in ("jump_host", "mfa", "time_limit") if c not in have]
        if missing:
            need("Access into the plant is brokered, verified and temporary",
                 "A standing remote login is the usual way into industrial equipment.", "3.7.5", missing)
    if "allow_list" not in have:
        need("Block everything except the listed traffic",
             "An open path carries more than the job needs.", "3.13.6", ["allow_list"])
    if "logged" not in have:
        need("Log and monitor every zone crossing", "An intrusion goes unnoticed.", "3.14.6", ["logged"])
    if {src, dst} & {"internet", "cloud"}:
        if "encrypted" not in have:
            need("Encrypt traffic that leaves the site", "Design data can be read in transit.",
                 "3.13.8", ["encrypted"])
        if "mfa" not in have and dst not in PLANT:
            need("Multi-factor sign-in from or to outside",
                 "A stolen password is enough to get in.", "3.5.3", ["mfa"])
    return out


def fix(flow):
    """The same job done in a way that meets the standard, or None when the connection has to be removed."""
    fixed = dict(flow, controls=list(flow["controls"]))
    if flow["dst"] == "safety":
        return None
    if "restricted" in (flow["src"], flow["dst"]):
        fixed["how"] = "media"
        fixed["controls"] = ["media_scan", "logged"]
        return fixed
    for _ in range(3):
        for f in check(fixed):
            fixed["controls"] += [c for c in f["missing"] if c not in fixed["controls"]]
    return fixed


def review(flow):
    findings = check(flow)
    fixed = fix(flow) if findings else None
    plan = None
    if findings:
        if fixed is None:
            plan = "Remove this connection. Read safety data through a one-way gateway instead."
        elif fixed["how"] != flow["how"]:
            plan = "Disconnect the link. Carry files in on scanned, logged media."
        else:
            plan = "Add: " + ", ".join(CONTROLS[c].lower() for c in fixed["controls"] if c not in flow["controls"])
    return dict(flow, src_name=ZONES[flow["src"]], dst_name=ZONES[flow["dst"]], findings=findings, plan=plan)


def milestone_status(flows, done, team):
    """What blocks each milestone, and whether the people on hand can clear it in time.

    Effort is in person-weeks; a role's work fits when effort <= people x weeks left."""
    out = []
    for m in MILESTONES:
        blockers = []
        for f in flows:
            if f["findings"] and {f["src"], f["dst"]} & set(m["zones"]):
                blockers.append({"kind": "connection", "id": f["id"], "title": f["name"], "role": "arch",
                                 "weeks": 2, "ref": "800-171 " + ", ".join(sorted({x["ref"] for x in f["findings"]}))})
        for key in m["evidence"]:
            if key not in done:
                title, ref, role, weeks, _ = EVIDENCE[key]
                blockers.append({"kind": "evidence", "id": key, "title": title, "role": role,
                                 "weeks": weeks, "ref": ref})
        short = []
        for role, name in ROLES.items():
            effort = sum(b["weeks"] for b in blockers if b["role"] == role)
            if effort > team.get(role, 0) * m["weeks"]:
                short.append({"role": role, "name": name, "effort": effort, "people": team.get(role, 0)})
        status = "ready" if not blockers else "at risk" if short else "on plan"
        out.append({"id": m["id"], "name": m["name"], "weeks": m["weeks"], "basis": m["basis"],
                    "status": status, "blockers": blockers, "short": short})
    return out


def brief(flows, milestones):
    bad = [f for f in flows if f["findings"]]
    lines = [f"Connections between zones that meet the standard: {len(flows) - len(bad)} of {len(flows)}."]
    for m in milestones:
        if m["status"] == "ready":
            lines.append(f"{m['name']} ({m['weeks']} weeks away): ready.")
            continue
        lines.append(f"{m['name']} ({m['weeks']} weeks away): {m['status']}, {len(m['blockers'])} open items.")
    decisions = []
    order = {"f1": 0, "f3": 1, "f7": 2}
    for f in sorted(bad, key=lambda f: order.get(f["id"], 3))[:3]:
        decisions.append(f"Approve the fix for \"{f['name']}\". Risk if we do not: {f['findings'][0]['why']}")
    hires = {}
    for m in milestones:
        for s in m["short"]:
            hires.setdefault(s["role"], (s["name"], m["name"], m["weeks"]))
    for name, milestone, weeks in hires.values():
        decisions.append(f"Open a role in {name.lower()}: the work before \"{milestone}\" does not fit "
                         f"in the {weeks} weeks left.")
    if decisions:
        lines += ["", "Decisions needed from leadership:"] + [f"{i}. {d}" for i, d in enumerate(decisions, 1)]
    else:
        lines += ["", "No decision needed this week."]
    return "\n".join(lines)
