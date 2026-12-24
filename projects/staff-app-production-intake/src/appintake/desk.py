"""Puts the pieces together: one state in, every decision out. The server keeps nothing between requests."""
import json
from functools import lru_cache
from pathlib import Path

from . import bundle, plan, policy
from .scan import scan

SAMPLES = Path(__file__).parent / "samples"
REGISTER = json.loads((SAMPLES / "register.json").read_text())
STOP_DATA = {"personal", "regulated"}
LIMIT_NAMES = {"engineer": "engineer hours", "security": "security review hours", "support": "support hours a month"}


@lru_cache(maxsize=32)
def sample_files(app: str, version: str) -> dict[str, str]:
    return bundle.from_text((SAMPLES / f"{app}.{version}.txt").read_text())


@lru_cache(maxsize=32)
def _sample_facts(app: str, version: str, hosts: tuple) -> str:
    return json.dumps(scan(sample_files(app, version), list(hosts)))


def versions(app: str) -> list[str]:
    return ["v1"] + [r["version"] for r in REGISTER["resubmissions"].get(app, [])]


def start_state() -> dict:
    return {**{k: REGISTER[k] for k in ("today", "limits", "rates", "approved_hosts", "acceptances")},
            "pins": [], "forms": {}, "sources": {}, "added": []}


def sources(state: dict, app: str) -> tuple[dict, str]:
    """The files of an app and which version they are: v1, v2, v3 or edited."""
    chosen = state["sources"].get(app, {})
    if chosen.get("files"):
        return chosen["files"], "edited"
    version = chosen.get("version") or "v1"
    return sample_files(app, version if version in versions(app) else "v1"), version


def many(n: float) -> str:
    return f"{n:,.0f}"


def listed(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1] if names else ""


def assess(state: dict, form: dict, files: dict, version: str) -> dict:
    today, hosts = state["today"], state["approved_hosts"]
    is_sample = version in versions(form["id"]) and any(a["id"] == form["id"] for a in REGISTER["apps"])
    facts = json.loads(_sample_facts(form["id"], version, tuple(hosts))) if is_sample else scan(files, hosts)
    tier = policy.tier(form, facts)
    level = tier["tier"]
    accepted = {a["control"]: a for a in state["acceptances"] if a["app"] == form["id"]}
    checks = []
    for rule in policy.CONTROLS:
        if rule["tier"] > level:
            continue
        if rule["id"] == "OWN-1":
            has = bool(form["backup"].strip())
            seen = {"state": "proven" if has else "open", "proof": f"{form['backup'].strip()} is named as backup",
                    "findings": [] if has else [{"file": "", "line": 0, "text": "", "key": "OWN-1",
                                                 "message": "Only the builder knows how this works"}]}
        else:
            seen = facts["controls"][rule["id"]]
        check = {**{k: rule[k] for k in ("id", "title", "hours", "fixer")}, "state": seen["state"],
                 "findings": seen["findings"], "proof": seen["proof"], "note": "", "may_accept": 0 < rule["until"] >= level,
                 "accepted": None}
        given = accepted.get(rule["id"])
        if check["state"] == "open" and given:
            new = [f for f in seen["findings"] if f["key"] not in given["covers"]]
            if given["until"] < today:
                check["note"] = f"The accepted risk ran out on {given['until']}"
            elif problem := policy.acceptance_problem(rule["id"], level, given["approver"], given["until"], given["instead"],
                                                      seen["findings"], today):
                check["note"] = f"The accepted risk no longer counts. {problem}"
            elif new:
                check["note"] = "The accepted risk does not cover this new finding"
                check["findings"] = new
            else:
                check["state"] = "accepted"
                check["accepted"] = {**given, "by": policy.APPROVERS[given["approver"]][0]}
        checks.append(check)
    left = [c for c in checks if c["state"] in {"open", "not read"} and not (c["state"] == "not read" and c["id"] != "READ-1")]
    later = [c for c in checks if c["state"] == "accepted"]
    now_hours = sum(c["hours"] for c in left)
    later_hours = sum(c["hours"] for c in later)
    stops = [c for c in left if policy.BY_ID[c["id"]]["stops"]
             and (c["id"] != "SEC-2" or STOP_DATA & {facts["data"]["level"], form["data"]})]
    return {"form": form, "version": version, "facts": facts, "tier": tier, "checks": checks, "left": left, "later": later,
            "engineer": now_hours, "later_hours": later_hours, "security": policy.SECURITY_HOURS[level],
            "support": policy.SUPPORT_HOURS[level], "stops": stops if form["live"] else [],
            "worth": policy.worth(form, level, now_hours + later_hours, state["rates"]),
            "differs": differences(form, facts),
            "release": "blocked" if left else "conditions" if later else "ready"}


def differences(form: dict, facts: dict) -> list[dict]:
    """The form next to the code. `gap` is true when the code shows more than the form says."""
    data, acts = facts["data"], facts["acts"]
    if not facts["read"]:
        return [{"what": w, "form": f, "code": "Not read", "gap": True, "at": None}
                for w, f in (("Data", form["data"]), ("What it does", form["action"]))]
    top = [e for e in data["evidence"] if e["level"] == data["level"]]
    outside = [h for h in facts["hosts"] if not h["approved"]]
    rows = [{"what": "Data", "form": form["data"],
             "code": f"{data['level']}: {', '.join(dict.fromkeys(e['what'] for e in top))}" if top else "no personal fields found",
             "gap": policy.DATA.index(data["level"]) > policy.DATA.index(form["data"]), "at": top[0] if top else None},
            {"what": "What it does", "form": form["action"],
             "code": "; ".join(dict.fromkeys(a["what"] for a in acts)) if acts else "changes nothing outside itself",
             "gap": bool(acts) and form["action"] != "writes", "at": acts[0] if acts else None}]
    if facts["hosts"]:
        rows.append({"what": "Where data goes", "form": "not asked",
                     "code": ", ".join(h["host"] + ("" if h["approved"] else " (not approved)") for h in facts["hosts"]),
                     "gap": any(h["data"] for h in outside), "at": outside[0] if outside else None})
    if facts["uses_model"]:
        bad = facts["unattended"]
        rows.append({"what": "Who decides", "form": "a person" if form["action"] == "drafts" else "not asked",
                     "code": f"the model: {bad[0]['what']} with no approval" if bad else "a person or a fixed list",
                     "gap": bool(bad), "at": bad[0] if bad else None})
    return rows


def collect(state: dict) -> list[dict]:
    result = []
    for base in REGISTER["apps"]:
        files, version = sources(state, base["id"])
        result.append(assess(state, {**base, **state["forms"].get(base["id"], {})}, files, version))
    for extra in state["added"]:
        form = {**extra["form"], **state["forms"].get(extra["form"]["id"], {})}
        files = state["sources"].get(form["id"], {}).get("files") or extra["files"]
        result.append(assess(state, form, files, "edited"))
    return result


def decide(state: dict) -> tuple[list[dict], dict]:
    apps = collect(state)
    names = {a["form"]["id"]: a["form"]["name"] for a in apps}
    candidates = []
    for a in apps:
        f, w = a["form"], a["worth"]
        pinned = f["id"] in state["pins"]
        homework = [c for c in a["left"] if c["fixer"] == "builder"]
        if f["covered_by"].strip():
            a["decision"], a["why"] = "replace", f"We already have this: {f['covered_by'].strip()}"
        elif a["tier"]["tier"] == 0:
            a["decision"] = "personal"
            a["why"] = ("Close first: " + "; ".join(c["title"].lower() for c in a["left"])) if a["left"] else \
                "Only the builder uses it and it changes nothing. No engineer needed"
        elif w["net"] <= 0 and not pinned:
            a["decision"] = "decline"
            a["why"] = (f"Costs more than it gives: saves ${many(w['gain'])} in a year, takes "
                        f"${many(w['run'] + w['support'] + w['once'])} to finish, run and support")
            if not f["measured"] and policy.worth({**f, "measured": True}, a["tier"]["tier"], a["engineer"] + a["later_hours"],
                                                  state["rates"])["net"] > 0:
                a["why"] += ". It would pay if the builder can show the claimed hours are real"
        elif homework:
            a["decision"] = "back"
            a["why"] = "Engineers cannot do this part: " + "; ".join(HOMEWORK[c["id"]] for c in homework)
        else:
            candidates.append({"id": f["id"], "name": f["name"], "net": w["net"], **{k: a[k] for k in plan.LIMITS}})
    chosen = plan.choose(candidates, state["limits"], state["pins"])
    for a in apps:
        id = a["form"]["id"]
        if "decision" in a:
            continue
        if id in chosen["taken"]:
            a["decision"] = "take"
            a["why"] = f"{a['engineer']} engineer hours to finish" if a["engineer"] else "Nothing left to build. Security review, then release" \
                if a["security"] else "Nothing left to build. It can go out"
            if a["later_hours"]:
                a["why"] += f". {a['later_hours']} more hours put off to {min(c['accepted']['until'] for c in a['later'])}"
            continue
        a["decision"] = "wait"
        why = chosen["waiting"].get(id, {})
        if over := why.get("never_fits"):
            a["why"] = "Too big for one cycle: needs " + listed([f"{o['needs']} {LIMIT_NAMES[o['limit']]}, you have {o['have']}" for o in over])
        elif "pushes_out" in why:
            out = [names[p] for p in why["pushes_out"]]
            a["why"] = (f"To take it, {listed(out)} would have to wait. " if out else "") + f"That is ${many(why['loses'])} a year less"
        elif why.get("blocked_by_pins"):
            a["why"] = f"Does not fit next to {listed([names[p] for p in why['blocked_by_pins']])}, which you put in the plan"
        else:
            a["why"] = "No plan fits. See the message above"
    return apps, chosen


HOMEWORK = {"OWN-1": "name a second person who can look after it", "QA-2": "write ten real cases with the right answer"}


def board(state: dict) -> dict:
    apps, chosen = decide(state)
    names = {a["form"]["id"]: a["form"]["name"] for a in apps}
    rows = [{"id": a["form"]["id"], "name": a["form"]["name"], "builder": a["form"]["builder"], "purpose": a["form"]["purpose"],
             "decision": a["decision"], "why": a["why"], "tier": a["tier"]["tier"], "form_tier": a["tier"]["form_tier"],
             "engineer": a["engineer"], "security": a["security"], "support": a["support"], "net": a["worth"]["net"],
             "live": a["form"]["live"], "release": a["release"], "pinned": a["form"]["id"] in state["pins"],
             "stop": bool(a["stops"]), "gaps": sum(d["gap"] for d in a["differs"])} for a in apps]
    order = ["take", "wait", "back", "decline", "replace", "personal"]
    rows.sort(key=lambda r: (order.index(r["decision"]), -r["net"]))
    stops = [{"id": a["form"]["id"], "name": a["form"]["name"], "people": a["form"]["people"],
              "findings": [{"message": f["message"], "file": f["file"], "line": f["line"]} for c in a["stops"] for f in c["findings"][:1]]}
             for a in apps if a["stops"]]
    accepted = []
    for a in apps:
        for c in a["checks"]:
            given = next((x for x in state["acceptances"] if x["app"] == a["form"]["id"] and x["control"] == c["id"]), None)
            if given:
                accepted.append({"app": a["form"]["id"], "name": a["form"]["name"], "control": c["id"], "title": c["title"],
                                 "by": policy.APPROVERS.get(given["approver"], ("Unknown",))[0], "until": given["until"],
                                 "instead": given["instead"], "hours": c["hours"], "note": c["note"],
                                 "state": "active" if c["state"] == "accepted" else "ended" if c["state"] == "open" else "closed",
                                 "days": (given["until"] - state["today"]).days})
    accepted.sort(key=lambda x: x["until"])
    return {"today": state["today"], "rows": rows, "stops": stops, "accepted": accepted,
            "waiting": sum(r["decision"] not in {"personal", "replace"} for r in rows),
            "limits": [{"id": k, "name": LIMIT_NAMES[k], "used": chosen["used"][k], "have": state["limits"][k]} for k in plan.LIMITS],
            "value": chosen["value"],
            "levers": [{**x, "name": LIMIT_NAMES[x["limit"]], "adds": [names[i] for i in x["adds"]], "drops": [names[i] for i in x["drops"]]}
                       for x in chosen["levers"]],
            "pin_cost": chosen["pin_cost"], "pin_pushes_out": [names[i] for i in chosen["pin_pushes_out"]],
            "impossible": [{**x, "name": LIMIT_NAMES[x["limit"]]} for x in chosen["impossible"]]}


def detail(state: dict, id: str) -> dict | None:
    apps, _ = decide(state)
    a = next((x for x in apps if x["form"]["id"] == id), None)
    if not a:
        return None
    offers = REGISTER["resubmissions"].get(id, [])
    current = next((o for o in offers if o["version"] == a["version"]), None)
    claims = []
    if current:
        for c in a["checks"]:
            said = current["claims"].get(c["id"])
            if said:
                claims.append({"id": c["id"], "said": said, "held": c["state"] in {"proven", "not needed", "accepted"},
                               "found": c["findings"][0]["message"] if c["findings"] else c["proof"] or "No longer needed"})
    turn = versions(id).index(a["version"]) if a["version"] in versions(id) else len(offers)
    extra = next((x["files"] for x in state["added"] if x["form"]["id"] == id), None)
    files = state["sources"].get(id, {}).get("files") or extra or sources(state, id)[0]
    return {**{k: a[k] for k in ("form", "version", "tier", "checks", "engineer", "later_hours", "security", "support", "worth",
                                 "differs", "release", "decision", "why")},
            "tier_name": policy.TIER_NAMES[a["tier"]["tier"]], "stop": bool(a["stops"]), "files": files,
            "note": current["note"] if current else "", "claims": claims,
            "next_version": {k: offers[turn][k] for k in ("version", "label")} if turn < len(offers) else None,
            "max_days": policy.MAX_DAYS.get(a["tier"]["tier"], 0)}


def accept(state: dict, asked: dict) -> dict:
    """Checks an acceptance and returns it with the exact findings it covers. Raises ValueError with the reason if refused."""
    a = next((x for x in collect(state) if x["form"]["id"] == asked["app"]), None)
    if not a:
        raise ValueError("There is no such app")
    check = next((c for c in a["checks"] if c["id"] == asked["control"]), None)
    if check and check["state"] == "accepted":
        raise ValueError(f"{asked['control']} is already accepted until {check['accepted']['until']}")
    # Findings from the scan, not from the check: an old acceptance may have hidden the ones it covered.
    found = (a["facts"]["controls"].get(asked["control"]) or {"findings": check["findings"] if check else []})["findings"]
    problem = policy.acceptance_problem(asked["control"], a["tier"]["tier"], asked["approver"], asked["until"], asked["instead"],
                                        found if check else [], state["today"])
    if problem:
        raise ValueError(problem)
    return {**asked, "covers": sorted({f["key"] for f in found})}


def rules() -> dict:
    return {"controls": [{k: c[k] for k in ("id", "title", "tier", "until", "hours", "fixer")} for c in policy.CONTROLS],
            "tiers": [{"tier": t, "name": n, "security": policy.SECURITY_HOURS[t], "support": policy.SUPPORT_HOURS[t],
                       "max_days": policy.MAX_DAYS.get(t, 0),
                       "approver": next((name for name, r in policy.APPROVERS.values() if r == t and t), "")}
                      for t, n in policy.TIER_NAMES.items()]}


def record(state: dict) -> str:
    """The decision record for the weekly meeting, as Markdown."""
    b = board(state)
    titles = {"take": "Take into production this cycle", "wait": "Wait", "back": "Back to the builder", "decline": "Do not build further",
              "replace": "Use the approved tool", "personal": "Keep as a personal tool"}
    out = [f"# Staff-built apps: decisions of {b['today']}", ""]
    out += ["Limits: " + ", ".join(f"{x['used']} of {x['have']} {x['name']}" for x in b["limits"]) + ".",
            f"First-year worth of the plan: ${many(b['value'])}.", ""]
    if b["impossible"]:
        out += ["**No plan fits.** " + "; ".join(f"the apps put in by hand need {x['needs']} {x['name']}, we have {x['have']}" for x in b["impossible"]), ""]
    if b["stops"]:
        out += ["## Switch off today", ""]
        out += [f"- **{one_line(s['name'])}** ({s['people']} people): " + "; ".join(f"{f['message']} ({f['file']}:{f['line']})" for f in s["findings"])
                for s in b["stops"]] + [""]
    for key, title in titles.items():
        rows = [r for r in b["rows"] if r["decision"] == key]
        if rows:
            out += [f"## {title}", ""] + [f"- **{one_line(r['name'])}** (tier {r['tier']}): {one_line(r['why'])}." for r in rows] + [""]
    active = [x for x in b["accepted"] if x["state"] == "active"]
    if active:
        out += ["## Accepted risks", ""]
        out += [f"- {one_line(x['name'])}, {x['control']}: {x['by']}, until {x['until']}. Instead: {one_line(x['instead'])}. "
                f"{x['hours']} hours still to do." for x in active] + [""]
    return "\n".join(out)


def one_line(text: str) -> str:
    return " ".join(text.split())
