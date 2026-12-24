"""One plain note per team, written from the report."""

from .tables import Settings

TEAMS = ("Engineering", "Operations", "Finance", "Sales")


def team_notes(report: dict, cause: dict, leaks: list[dict], s: Settings) -> list[dict]:
    out = []
    for team in TEAMS:
        lines = []
        if team == "Engineering" and cause["found"]:
            lines.append(f"FIRST: {cause['broken_inside']} of {cause['inside']} paid requests failed where "
                         f"{' and '.join(cause['conditions'])}. Outside that group: {cause['broken_outside']} of "
                         f"{cause['outside']}. First one paid {cause['first']}.")
            if cause["next"]:
                lines.append(f"NEXT TO FAIL if nothing changes: {', '.join(cause['next'])}, as soon as the client pays.")
        if team == "Engineering":
            lines += [f"{x['project_id']} of {x['belongs_to']} can be opened by {x['opened_by']} since {x['since']}. "
                      "Tell whoever handles privacy incidents." for x in leaks]
        for i in report["items"]:
            for b in i["breaks"]:
                if b["owner"] != team or (b["kind"] == "wrong_client" and leaks):
                    continue
                act = ", then ".join(x["label"] for x in b["steps"]) or " / ".join(x["label"] for x in b["choices"])
                lines.append(f"{i['request_id']} {i['client']}, needed by {i['needed_by']}: {b['title']}. {b['why']}"
                             + (f" {'Repair' if b['steps'] else 'Choose'}: {act}." if act else ""))
        if team == "Finance":
            lines += [f"{p['payment_id']}, ${p['amount']}: its deal {p['deal_id']} is not in the CRM export."
                      for p in report["unplaced_payments"]]
        out.append({"team": team, "count": len(lines),
                    "text": "\n".join([f"{team}, open as of {s.as_of}", *(f"- {x}" for x in lines or ["Nothing open."])])})
    return out
