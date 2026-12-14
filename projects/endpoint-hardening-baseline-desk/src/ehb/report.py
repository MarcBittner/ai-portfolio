from ehb.engine import BY_ID


def build(s: dict) -> str:
    h = s["assessment"]["host"]
    out = [f"ENDPOINT HARDENING BASELINE EVIDENCE: {h['name']} ({h['os']}, {h['role']})", f"Scan {s['id']}", ""]
    sm = s["assessment"]["summary"]
    out.append(f"{sm['pass']} of {sm['controls']} controls meet the baseline. SOC 2 criteria with open gaps: "
               f"{', '.join(sm['soc2_gaps']) or 'none'}.")
    out.append("")
    for f in s["assessment"]["findings"]:
        if f["status"] == "pass" and not f["simulated"]:
            out.append(f"[{f['id']}] {f['title']}: meets baseline ({f['observed']}). SOC 2 {', '.join(f['soc2'])}.")
    out.append("")
    for cid, d in s["decisions"].items():
        c = BY_ID[cid]
        out.append(f"[{cid}] {c['title']}: GAP, {c['severity']}, due in {d['due_days']} days, owner {c['owner']}. "
                   f"SOC 2 {', '.join(c['soc2'])}; {', '.join(c['privacy']) or 'no privacy mapping'}.")
        out.append(f"  Decision: {d['action']} by {d['reviewer']} ({d['source']})")
        if d["action"] == "approve":
            out.append("  Change (dry run, not executed):")
            out += ["    " + ln for ln in d["script"].splitlines()]
            out.append("  Re-check after change: simulated pass.")
    out.append("")
    out.append("Findings come from code that reads the host export; model text is limited to drafted remediation scripts that passed the script guard and a named reviewer.")
    return "\n".join(out)
