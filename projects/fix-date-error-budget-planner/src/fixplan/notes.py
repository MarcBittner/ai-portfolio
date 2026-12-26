from .model import Week, fmt, num


def write(week: Week, report: dict) -> list[dict]:
    """One note per client: what goes out, what it costs, what will be late."""
    out = []
    for c in report["clients"]:
        mine = [x for x in report["changes"] if x["client"] == c["id"]]
        lines = [f"{c['name']}: change plan for {fmt(week.day(0))} to {fmt(week.day(13))}", ""]
        planned = sorted((x for x in mine if x["day"] is not None), key=lambda x: x["day"])
        if planned:
            lines.append("Going out:")
            lines += [f"- {x['day_label']}: {x['title']}, up to {num(x['downtime'])} min of downtime"
                      + (f" (date {x['due_label']})" if x["due"] else "") for x in planned]
        else:
            lines.append("No change is planned.")
        off = [x for x in mine if x["state"] in ("late", "missed")]
        for x in off:
            lines += ["", f"Will miss its date: {x['title']}, due {x['due_label']}."]
            lines.append(f"It goes out on {x['day_label']}." if x["day"] is not None
                         else "It has no place in this plan.")
            reasons = list(dict.fromkeys(d["text"] for d in x["days"]))
            if reasons:
                lines.append(f"What stands in the way before the date: {'; '.join(reasons)}.")
            lines.append("Please say whether a late date can be accepted, or what could make room before it.")
        left = c["days"][-1]["left"]
        lines += ["", f"Error budget at {c['slo']:g}%: {num(c['allowance'])} min in 28 days, {num(c['spent'])} used by "
                  f"incidents on the first day, {num(left)} left at the end of the plan"
                  + ("." if c["counts"] else ". Planned downtime does not count under this contract.")]
        out.append({"client": c["id"], "name": c["name"], "off_date": len(off), "text": "\n".join(lines)})
    return out
