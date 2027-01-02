"""Read a step's plan before it can be approved: only that step's connectors change, nothing is destroyed."""

import json

from reportforecast.engine import DATA

CONNECTOR = 'aws_transfer_connector.partner["{}"]'


def committed(folder=DATA):
    return json.loads((folder / "plans.json").read_text())


def plan_for(choice, step):
    return committed()["plans"][choice][step]


def check(plan, partners):
    """The reasons to refuse this plan; an empty list when it may be approved."""
    problems = []
    records = {r["address"]: r for r in plan["resource_changes"]}
    profiles = {}
    for which in ("old", "new"):
        record = records.get(f'aws_transfer_profile.ours["{which}"]')
        if record is None or record["change"]["actions"] != ["no-op"]:
            problems.append(f"Our {which} certificate's profile must stay exactly as it is.")
        else:
            profiles[which] = record["change"]["after"]["profile_id"]

    wanted = {CONNECTOR.format(p): p for p in partners}
    for address, record in records.items():
        actions = record["change"]["actions"]
        if "delete" in actions:
            problems.append(f"The plan would destroy {address}.")
        elif actions != ["no-op"] and address not in wanted:
            problems.append(f"The plan changes {address}, which this step does not name.")

    for address, partner in wanted.items():
        change = records.get(address, {}).get("change")
        if not change or change["actions"] != ["update"]:
            problems.append(f"The plan does not switch {partner.title()}.")
            continue
        before, after = change["before"], change["after"]
        old, new = (dict(side["as2_config"][0]) for side in (before, after))
        moved = (old.pop("local_profile_id", None), new.pop("local_profile_id", None))
        if moved != (profiles.get("old"), profiles.get("new")):
            problems.append(f"{partner.title()} does not move from the old certificate to the new one.")
        rest = {k: v for k, v in before.items() if k != "as2_config"}
        if old != new or rest != {k: v for k, v in after.items() if k != "as2_config"}:
            problems.append(f"The plan changes more than one setting for {partner.title()}.")
    return problems
