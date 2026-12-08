from gap.engine import AS_OF


def build(a: dict) -> str:
    s = a["summary"]
    lines = [f"# Preliminary compliance gap assessment (as of {AS_OF.isoformat()})", "",
             f"Change: {a['text']}", "",
             f"{s['controls']} controls apply, {s['gaps']} need work "
             f"(P1 {s['by_priority']['P1']}, P2 {s['by_priority']['P2']}, P3 {s['by_priority']['P3']}).", "",
             "Every conclusion below was decided by a named reviewer. Model-drafted text is marked.", ""]
    for f in a["findings"]:
        d = a["decisions"].get(f["control"])
        if not f["priority"]:
            continue
        fw = "; ".join(f"{k} {', '.join(v)}" for k, v in f["frameworks"].items())
        lines += [f"## {f['control']} {f['title']} ({f['priority']}, due in {f['due_days']} days)",
                  f"Status: {f['status_label']}. {f['reason']}", f"Frameworks: {fw}", f"Owner: {f['owner']}",
                  f"Remediation: {d['text']}", f"Decision: {d['action']} by {d['reviewer']} ({d['source']})", ""]
    return "\n".join(lines)
