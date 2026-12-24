"""Maintenance plan: what goes dark, when it is safe, and how to back out."""

from . import wan


def plan(target: str, fixes: tuple[str, ...] = ()) -> dict:
    label = wan.failures(fixes)[target]
    after = wan.simulate([target], fixes)
    offline = [s["name"] for s in after["sites"] if s["active"] is None]
    short = [
        f"{s['name']}: {x['name']}"
        for s in after["sites"]
        if s["active"] is not None
        for x in s["services"]
        if x["state"] != "ok"
    ]
    if offline:
        verdict, window = "Do not run as planned", "Only with the site closed, or after adding a second path."
    elif short:
        verdict, window = "Run after hours", "Tuesday or Wednesday, 10 pm to 2 am site time."
    else:
        verdict, window = "Safe to schedule", "Any change window; traffic moves to the other path."
    kind, name = target.split(":", 1)
    what = {"edge": f"replace or upgrade {name}", "circuit": f"carrier work on {name}", "carrier": f"{name} maintenance"}
    lines = [
        f"CHANGE: {what[kind]}",
        f"RISK: {verdict}. {window}",
        "",
        "IMPACT WHILE IT IS DOWN",
        *([f"- OFFLINE: {s}" for s in offline] + [f"- short of bandwidth: {s}" for s in short] or ["- none"]),
        "",
        "BEFORE",
        "- Save the running config and confirm the backup restores on the same model.",
        "- Check every backup circuit is up and its tunnel has passed traffic today.",
        "- Tell the site lead and the help desk the window and the fallback phone number.",
        "",
        "DURING",
        f"- Take {name} out of service; watch the tunnels move to the other circuit.",
        "- Place one test card payment and one test call from each affected site.",
        "",
        "BACK OUT IF",
        "- Payments or phones are not working 15 minutes after the change.",
        "- Return traffic to the old path, restore the saved config, run the two tests again.",
        "",
        "AFTER",
        "- Update the diagram, the inventory and the support contract record.",
    ]
    return {"target": target, "label": label, "verdict": verdict, "offline": offline, "short": short,
            "runbook": "\n".join(lines)}
