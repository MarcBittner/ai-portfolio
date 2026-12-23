import copy
import csv
import io
import re
from datetime import UTC, datetime

from . import model

FRESH_DAYS = 30


class Refused(Exception):
    pass


def _git(env):
    """What the repository says each component should be in an environment."""
    values = {k: v[2] for k, v in model.COMPONENTS.items()}
    if env == "dev":
        values.update(model.CANDIDATE)
    return values


def new_state():
    main = _git("production")
    dev = _git("dev")
    dev["logs"] = "30 days"
    staging = dict(main)
    staging["rule"] = "Onset date optional (edited by hand during a demo)"
    users = model.production_users()
    stale = copy.deepcopy(users)
    stale[0]["permset"] = False
    state = {
        "envs": {
            "dev": {"age_days": 94, "masked": False, "values": dev, "users": stale,
                    "cases": copy.deepcopy(model.CASES), **model.SETTINGS["sandbox"]},
            "staging": {"age_days": 41, "masked": False, "values": staging, "users": copy.deepcopy(users),
                        "cases": copy.deepcopy(model.CASES), **model.SETTINGS["sandbox"]},
            "production": {"age_days": None, "masked": False, "values": dict(main), "users": users,
                           "cases": copy.deepcopy(model.CASES), **model.SETTINGS["production"]},
        },
        "git": {"staging": dict(main), "production": dict(main)},
        "released": [],
        "audit": [],
        "steps": {},
    }
    return state


def expected(state, env):
    return _git("dev") if env == "dev" else state["git"][env]


def log(state, who, action, detail):
    state["audit"].append({"at": datetime.now(UTC).isoformat(timespec="seconds"),
                           "who": who, "action": action, "detail": detail})


def drift(state, env):
    want = expected(state, env)
    return [k for k, v in state["envs"][env]["values"].items() if v != want[k]]


def diagnose(user, env):
    """Every reason this person cannot sign in and work in a sandbox, in the order to fix them."""
    problems = []
    if user["frozen"]:
        problems.append({"code": "frozen", "cause": "Account is frozen, copied from production.",
                         "fix": "Unfreeze in this sandbox only"})
    if not user["email_valid"]:
        problems.append({"code": "email", "cause": "Refresh added .invalid to the email, so the password reset "
                         "never arrives.", "fix": "Restore email and send a reset"})
    if not user["ip_allowed"]:
        problems.append({"code": "ip", "cause": "Profile login IP range does not include the contractor VPN.",
                         "fix": "Add the VPN range to this sandbox profile"})
    if not user["permset"]:
        cause = "Permission set Case Investigator is not assigned."
        if user["asked_for"]:
            cause += f" The request asked for {user['asked_for']}; that grants far more than the work needs."
        problems.append({"code": "permset", "cause": cause, "fix": "Assign Case Investigator only"})
    return problems


def blocked_users(state, env):
    out = []
    for u in state["envs"][env]["users"]:
        problems = diagnose(u, env)
        if problems:
            out.append({"id": u["id"], "name": u["name"], "role": u["role"], "problems": problems})
    return out


def mask(case, n):
    return {**case, "name": f"Test Person {n:03d}", "dob": case["dob"][:4] + "-01-01", "phone": f"555-010-{n:04d}"}


def leaked(cases):
    """Production identifiers still present in a sandbox."""
    real = {c[k] for c in model.CASES for k in ("name", "dob", "phone")}
    return sum(1 for c in cases for k in ("name", "dob", "phone") if c[k] in real)


def refresh(state, env, who="Platform engineer", discard=False):
    if env not in model.SANDBOXES:
        raise Refused("Only a sandbox can be refreshed. Production is the source.")
    lost = drift(state, env)
    if lost and not discard:
        names = ", ".join(model.COMPONENTS[k][0] for k in lost)
        raise Refused(f"Refresh would overwrite hand edits that are not in git: {names}. "
                      "Save them to git, or tick 'discard hand edits'.")
    prod = state["envs"]["production"]
    box = state["envs"][env]
    steps = []

    def step(name, result):
        steps.append({"name": name, "result": result})

    step("Compare with git", f"{len(lost)} hand edit(s) discarded" if lost else "no hand edits")
    box["values"] = dict(prod["values"])
    box["users"] = copy.deepcopy(prod["users"])
    step("Copy production metadata and records", f"{len(prod['cases'])} case records, {len(box['users'])} users")
    box["cases"] = [mask(c, i + 1) for i, c in enumerate(prod["cases"])]
    remaining = leaked(box["cases"])
    if remaining:
        raise Refused(f"Masking left {remaining} production identifiers; refresh stopped.")
    box["masked"] = True
    step("Mask protected health information", "name, date of birth, phone; 0 production identifiers left")
    box["outbound"] = model.SETTINGS["sandbox"]["outbound"]
    step("Turn off outbound email and text", "no patient can be contacted from this sandbox")
    box["lab_feed"] = model.SETTINGS["sandbox"]["lab_feed"]
    step("Point the lab feed at the test endpoint", box["lab_feed"])
    want = expected(state, env)
    ahead = [model.COMPONENTS[k][0] for k, v in want.items() if v != prod["values"][k]]
    if ahead:
        box["values"] = want
        step("Re-apply work from git that production does not have", ", ".join(ahead))
    for u in box["users"]:
        u["email_valid"] = u["tester"]
    restored = sum(u["tester"] for u in box["users"])
    step("Restore tester logins", f"{restored} on the tester list restored; others keep .invalid")
    box["age_days"] = 0
    waiting = len(blocked_users(state, env))
    step("Check every user can sign in", f"{waiting} still cannot; see Sign-in problems")
    state["steps"][env] = steps
    log(state, who, "refresh", f"{model.ENVS[env]} refreshed from production and masked")
    return steps


def fix_user(state, env, user_id, code, who="Platform engineer"):
    if env not in model.SANDBOXES:
        raise Refused("Sign-in repair here is for sandboxes only.")
    user = next((u for u in state["envs"][env]["users"] if u["id"] == user_id), None)
    if not user or code not in [p["code"] for p in diagnose(user, env)]:
        raise Refused("That problem is not open for this user.")
    key, value = {"frozen": ("frozen", False), "email": ("email_valid", True),
                  "ip": ("ip_allowed", True), "permset": ("permset", True)}[code]
    user[key] = value
    log(state, who, "access", f"{user['name']} in {model.ENVS[env]}: fixed {code}")


def capture(state, env, key, who="Platform engineer"):
    """Keep a hand edit: write it to git, or put the git version back."""
    if env not in state["git"] or key not in drift(state, env):
        raise Refused("Nothing to capture for that component.")
    if env == "production":
        raise Refused("Production changes only arrive through a release.")
    state["git"][env][key] = state["envs"][env]["values"][key]
    log(state, who, "git", f"saved hand edit of {model.COMPONENTS[key][0]} from {model.ENVS[env]}")


def revert(state, env, key, who="Platform engineer"):
    if env not in model.ENVS or key not in drift(state, env):
        raise Refused("Nothing to restore for that component.")
    state["envs"][env]["values"][key] = expected(state, env)[key]
    log(state, who, "deploy", f"restored {model.COMPONENTS[key][0]} in {model.ENVS[env]} from git")


def gate(state, target, approver=""):
    if target not in ("staging", "production"):
        raise Refused("Release to staging or production.")
    box = state["envs"][target]
    edits = drift(state, target)
    checks = [
        {"name": "No hand edits in the target", "ok": not edits,
         "detail": "matches git" if not edits else ", ".join(model.COMPONENTS[k][0] for k in edits)},
    ]
    if target == "staging":
        checks.append({"name": f"Staging refreshed in the last {FRESH_DAYS} days",
                       "ok": box["age_days"] <= FRESH_DAYS, "detail": f"{box['age_days']} days old"})
        checks.append({"name": "No protected health information in staging", "ok": box["masked"],
                       "detail": "masked" if box["masked"] else "unmasked copy of production records"})
    else:
        checks.append({"name": "Deployed to staging first", "ok": "staging" in state["released"],
                       "detail": "done" if "staging" in state["released"] else "not yet"})
        ok = approver in model.APPROVERS and approver != model.CHANGE["author"]
        detail = f"approved by {approver}" if ok else (
            "the author cannot approve their own change" if approver == model.CHANGE["author"] else "no approver")
        checks.append({"name": "A second person approved", "ok": ok, "detail": detail})
    return checks


def release(state, target, approver=""):
    if target in state["released"]:
        raise Refused(f"{model.CHANGE['id']} is already in {model.ENVS[target]}.")
    failed = [c["name"] for c in gate(state, target, approver) if not c["ok"]]
    if failed:
        log(state, "Release pipeline", "blocked", f"{model.CHANGE['id']} to {target}: {'; '.join(failed)}")
        raise Refused("Blocked: " + "; ".join(failed))
    for k in model.CHANGE["items"]:
        state["envs"][target]["values"][k] = model.CANDIDATE[k]
        state["git"][target][k] = model.CANDIDATE[k]
    state["released"].append(target)
    log(state, approver or "Release pipeline", "release", f"{model.CHANGE['id']} deployed to {model.ENVS[target]}")


def audit_csv(state):
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=["at", "who", "action", "detail"], lineterminator="\n")
    w.writeheader()
    for row in state["audit"]:
        w.writerow({k: re.sub(r"^([=+\-@])", r"'\1", v) for k, v in row.items()})
    return out.getvalue()


def view(state):
    envs = []
    for key, label in model.ENVS.items():
        e = state["envs"][key]
        sandbox = key in model.SANDBOXES
        envs.append({"key": key, "label": label, "sandbox": sandbox, "age_days": e["age_days"],
                     "masked": e["masked"], "lab_feed": e["lab_feed"], "outbound": e["outbound"],
                     "drift": drift(state, key), "blocked": blocked_users(state, key) if sandbox else [],
                     "cases": e["cases"], "steps": state["steps"].get(key, [])})
    components = [{"key": k, "label": v[0], "kind": v[1],
                   "values": {env: state["envs"][env]["values"][k] for env in model.ENVS},
                   "drift": {env: k in drift(state, env) for env in model.ENVS}}
                  for k, v in model.COMPONENTS.items()]
    return {"envs": envs, "components": components, "change": model.CHANGE, "approvers": model.APPROVERS,
            "released": state["released"], "audit": list(reversed(state["audit"]))}
