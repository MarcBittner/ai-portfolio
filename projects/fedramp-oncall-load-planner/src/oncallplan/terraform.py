"""The changes that may ship, as a locals map an alarm module can read, so the change is reviewed and audited."""


def text(value: str) -> str:
    safe = value.replace("\\", "\\\\").replace('"', '\\"').replace("${", "$${").replace("%{", "%%{")
    return f'"{safe}"'


def render(rules: list[dict], signer: str, n_weeks: int) -> str:
    ready = [r for r in rules if r["ships"]]
    if not ready:
        return ""
    out = ["# Alert routing changes that passed a replay of real pages. Feed this map to your alarm module.",
           "# With period = 60, a hold of N minutes is N of N datapoints.", "locals {", "  alarm_routing = {"]
    for r in ready:
        change = r["chosen"]
        fields = [("boundary", text(r["boundary"])), ("route", text("ticket" if change["ticket"] else "page"))]
        if change["hold"]:
            fields += [("period", "60"), ("evaluation_periods", str(change["hold"])),
                       ("datapoints_to_alarm", str(change["hold"]))]
        fields.append(("group_minutes", str(change["group"])))
        fields.append(("evidence", text(f"{n_weeks} weeks replayed: {r['pages']} pages to {r['after']}, "
                                        "no real page lost or late")))
        if r["security"] and r["boundary"] == "fedramp":
            fields.append(("security_signoff", text(signer)))
        out.append(f"    {text(r['key'])} = {{")
        width = max(len(name) for name, _ in fields)
        out += [f"      {name.ljust(width)} = {value}" for name, value in fields]
        out.append("    }")
    out += ["  }", "}", ""]
    return "\n".join(out)
