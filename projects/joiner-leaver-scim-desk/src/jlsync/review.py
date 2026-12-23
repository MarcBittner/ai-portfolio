"""Access review: compare the HR roster with what the apps and Macs really hold."""
import csv
import io

from . import data
from .sync import apply, group_op, mac_step, patch


def findings(directory, people):
    by_email = {data.email(p["name"]): p for p in people.values()}
    out = []

    def add(control, who, what, step):
        out.append({"id": f"F{len(out) + 1}", "control": control, "who": who, "what": what, "step": step})

    off = {"op": "replace", "path": "active", "value": False}
    for app, users in directory.users.items():
        for email, u in users.items():
            person = by_email.get(email)
            if not u["active"]:
                continue
            if not person:
                add("CC6.2", u["displayName"], f"{data.APPS[app]} account with no HR record", patch(app, email, "Deactivate account", off))
            elif person["status"] == "terminated":
                add("CC6.3", person["name"], f"Left the company but {data.APPS[app]} is still active", patch(app, email, "Deactivate account", off))
            else:
                extra = u["groups"] - set(data.ROLES[person["department"]][app])
                if extra:
                    add("CC6.3", person["name"], f"{data.APPS[app]} group outside role: {', '.join(sorted(extra))}",
                        patch(app, email, "Remove extra group", group_op("remove", extra)))
    for email, mac in directory.macs.items():
        if mac["locked"]:
            continue
        if not mac["filevault"]:
            add("CC6.1", mac["owner"], "Mac disk is not encrypted (FileVault off)", mac_step("Apply security profile", "baseline", email))
        if mac["macos"] != data.MIN_MACOS:
            add("CC7.1", mac["owner"], f"Mac runs macOS {mac['macos']}, minimum is {data.MIN_MACOS}", mac_step("Update macOS", "update_os", email))
    return out


def fix(directory, people, finding):
    """Finding ids move as findings close, so the caller names the person and the problem."""
    for f in findings(directory, people):
        if (f["who"], f["what"]) == finding:
            return apply(directory, f["step"])
    return None


def evidence_csv(found, log):
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["record", "time_utc", "soc2_criterion", "person", "system", "detail", "result"])
    for f in found:
        w.writerow(["open finding", "", f["control"], f["who"], f["step"]["label"], f["what"], "open"])
    for r in log:
        for s in r["steps"]:
            w.writerow([r["kind"], r["at"], "", r["who"], s["label"], s["action"], s["status"] or "not sent"])
    return out.getvalue()
