"""The decision as plain text for the incident ticket."""

from datetime import timedelta

from .models import Scenario


def work_note(s: Scenario, result: dict) -> str:
    def clock(minute: float) -> str:
        return (s.now + timedelta(minutes=minute)).strftime("%H:%M")

    plans = result["plans"]
    out = [
        f"DECISION {s.now:%Y-%m-%d %H:%M} UTC: {result['headline']}",
        f"Incident: {s.title}. Running for {s.elapsed} min. Repair at {s.east_name} estimated at {s.repair} min.",
        (f"Lost time expected: {plans['advice']['lost']:,} user-minutes. Repair in place: {plans['hold']['lost']:,}."
         f" Move everything now: {plans['blind']['lost']:,}."),
        "",
    ]
    for x in result["services"]:
        if x["decision"] in ("hold", "done"):
            out.append(f"{x['label']}: {'HOLD' if x['decision'] == 'hold' else 'DONE'}. {x['reason']}")
            continue
        out.append(f"{x['label']}: MOVE {x['moved']:,} of {x['users']:,} at {clock(x['cutover'])}. {x['reason']}")
        if x["break_even"]:
            out.append(f"  Turns into a loss if the repair lands before {clock(x['break_even'])}.")
        fixes = {f["id"]: f for f in x["fixes"]}
        for step in x["schedule"]:
            f = fixes[step["id"]]
            out.append(f"  {clock(step['start'])}-{clock(step['end'])} engineer {step['engineer']}: {f['title']}"
                       f" (agree with: {f['owner']})")
            out += [f"    {line}" for line in f["command"].split("\n")]
        accepted = next((k for k in x["findings"] if k["kind"] == "waf_accepted"), None)
        if accepted:
            out.append(f"  RISK ACCEPTED: {accepted['title']}. {accepted['detail']}")
    return "\n".join(out)
