"""Check everyone who left against every app the chosen sources name."""

from datetime import UTC, datetime

from . import apps, timing
from .apps import TODAY
from .files import Bundle
from .match import Directory, Person

GROUPS = ["open", "late", "ask", "time not proven", "early", "same day"]
GROUP_KEYS = {"open": "open", "late": "late", "ask": "ask", "time not proven": "unproven", "early": "early",
              "same day": "ok"}
# A list exported before this moment may not hold the last evening of the quarter in Denver.
QUARTER_END = datetime(2027, 1, 1, 7, tzinfo=UTC)


def long_date(day) -> str:
    return f"{day:%B} {day.day}, {day.year}"


def why_not_checked(bundle: Bundle, app: str) -> str | None:
    listed = bundle.lists.get(app)
    if listed is None:
        return "nobody has sent a user list yet"
    if listed.exported_at < QUARTER_END:
        return f"the list is from {long_date(listed.exported_at)}, before the quarter ended"
    if len(listed.rows) < listed.users_in_app:
        return f"the list stops at {len(listed.rows)} rows, the app says it has {listed.users_in_app} users"
    return None


def _judge(account: dict, person: Person) -> tuple[str, dict]:
    if account["active"]:
        return "open", {}
    if not account["closed_at"]:
        return "time not proven", {}
    verdict = timing.judge(account["closed_at"], person.latest["last_day"], person.office)
    if account["closed_at"].date() < person.latest["start_date"]:
        return "same day", verdict  # closed at the end of an earlier stay
    return verdict["result"], verdict


def _cause(bundle: Bundle, person: Person, app: str, how: str, finding: dict) -> tuple[str, str]:
    result = finding["result"]
    if result == "same day":
        return "", ""
    if result == "ask":
        held = "only a name" if "name only" in finding["matched_by"] else "an address that two people have had"
        return (f"The app holds {held}.", "Have the app record the work address and the employee number.")
    if how != "signin":
        return ("The app is not behind the company sign-in.",
                "Put it behind the company sign-in, or name an owner who gets the leaver note.")
    if result == "time not proven":
        return ("The app's list does not say when it was closed.", "Keep the app's own record of the removal.")
    if result == "early":
        return ("The account was closed before the last day began.", "Set the closing time to the end of the last day.")
    told, last_day = person.latest["it_told_at"], person.latest["last_day"]
    if told and (days := (timing.local(told, person.office).date() - last_day).days) > 0:
        return (f"HR told IT {days} day{'s' if days != 1 else ''} after the last day.",
                "HR sends the leaver note on the day notice is given.")
    if any((row["employee_number"], app) in bundle.ticks for row in person.rows):
        return ("The step was ticked and the app never confirmed.",
                "Tick the step only when the app's own list shows it closed.")
    if result == "open":
        return ("No step closed this account.", "Add the app to the leaver steps.")
    return ("The step ran after midnight.", "Schedule the step for the end of the last working day.")


def _how_found(how: str, result: str) -> str:
    if how == "signin":
        return "This app is behind the company sign-in, the one login that opens many apps."
    first = {"card": "Finance pays for this app.", "log": "People opened this app with their work Google account."}
    reach = ", so the leaver steps never reached it." if result == "open" else "."
    return f"{first[how]} It is not behind the company sign-in{reach}"


def _next_step(finding: dict, entry: dict, job: dict | None) -> str:
    owner, named = entry["owner"], f"{entry['owner']}, {entry['role']},"
    today = f"today, {TODAY:%A}, {long_date(TODAY)}"
    if finding["result"] == "open" and job:
        return f"Hand over the {job['job']} first, then close the account. {named} is asked {today}."
    if finding["result"] == "open":
        return f"{named} closes the account {today}."
    if finding["result"] == "ask":
        return f"{named} says whose account it is {today}."
    if finding["result"] == "time not proven":
        return f"{owner} gets the removal record from the app {today}."
    return f"{owner} takes up the repair below {today}."


def _findings(bundle: Bundle, directory: Directory, found: dict, checked: list[str]) -> dict[int, list[dict]]:
    by_person: dict[int, list[dict]] = {}
    for app in checked:
        listed, entry = bundle.lists[app], found[app]
        for account in listed.rows:
            rule, people = directory.match(account)
            asked = rule.startswith("ask")
            for person in (p for p in people if p.leaver):
                result, verdict = _judge(account, person)
                if asked:
                    if result == "same day":
                        continue
                    result = "ask"
                job = next((j for j in bundle.jobs if j["app"] == app and j["account"] == account["email"]), None)
                finding = {
                    "app": app, "row": account["row"], "account": account["email"] or account["name"],
                    "result": result, "matched_by": rule.removeprefix("ask: "), "how": entry["how"],
                    "owner": entry["owner"], "job": job["job"] if job else None,
                    "closed_utc": account["closed_at"], "closed_local": verdict.get("local"),
                    "hours": verdict.get("hours"), "seen": account["seen"], "file": listed.file,
                    "sha256": listed.sha256, "file_date": listed.exported_at,
                    "candidates": [{"name": p.name, "office": p.office, "left": p.leaver} for p in people]
                    if asked else [],
                }
                finding["cause"], finding["repair"] = _cause(bundle, person, app, entry["how"], finding)
                finding["how_found"] = _how_found(entry["how"], result)
                finding["next_step"] = _next_step(finding, entry, job)
                if result == "open":
                    finding["days_open"] = (TODAY - person.latest["last_day"]).days
                    finding["price"] = apps.monthly_price(bundle, app)
                by_person.setdefault(id(person), []).append(finding)
    return by_person


def _weight(finding: dict) -> tuple:
    """Smaller is worse."""
    return (GROUPS.index(finding["result"]), not finding["job"], -finding.get("days_open", 0),
            -(finding["hours"] or 0), finding["app"])


def sentence(counts: dict, checked: int, not_checked: int, total: int) -> str:
    n = counts
    parts = [
        f"{n['ok']} lost all access the same day",
        f"{n['late']} {'was' if n['late'] == 1 else 'were'} closed late",
        f"{n['open']} still {'has' if n['open'] == 1 else 'have'} access",
    ]
    if n["ask"]:
        parts.append(f"{n['ask']} may still have access")
    if n["unproven"]:
        parts.append(f"{n['unproven']} {'has' if n['unproven'] == 1 else 'have'} no proven closing time")
    if n["early"]:
        parts.append(f"{n['early']} {'was' if n['early'] == 1 else 'were'} closed too early")
    gap = f", with {not_checked} more not checked" if not_checked else ""
    return (f"In the {checked} apps we checked{gap}, {total} people left: "
            f"{', '.join(parts[:-1])} and {parts[-1]}.")


def run(bundle: Bundle, level: int) -> dict:
    directory = Directory(bundle.people, bundle.shared)
    found = apps.app_list(bundle, level)
    not_checked = [{"app": a, "reason": why, "owner": found[a]["owner"]}
                   for a in found if (why := why_not_checked(bundle, a))]
    skipped = {n["app"] for n in not_checked}
    checked = [a for a in found if a not in skipped]
    findings = _findings(bundle, directory, found, checked)

    people = []
    for person in sorted((p for p in directory.people if p.leaver), key=lambda p: p.latest["last_day"]):
        mine = sorted(findings.get(id(person), []), key=_weight)
        worst = mine[0] if mine else None
        group = GROUP_KEYS[worst["result"]] if worst else "ok"
        people.append({
            "name": person.name, "office": person.office, "zone": timing.ZONES[person.office],
            "last_day": person.latest["last_day"].isoformat(), "group": group,
            "cause": worst["cause"] if worst else "", "findings": mine,
            "numbers": [r["employee_number"] for r in person.rows],
        })
    counts = {key: sum(p["group"] == key for p in people) for key in GROUP_KEYS.values()}

    card = None
    order = [GROUP_KEYS[g] for g in GROUPS[:-1]]
    troubled = [p for p in people if p["group"] != "ok"]
    if troubled:
        person = min(troubled, key=lambda p: (order.index(p["group"]), _weight(p["findings"][0])[1:]))
        worst = person["findings"][0]
        card = {**worst, "name": person["name"], "office": person["office"], "last_day": person["last_day"],
                "group": person["group"], "price": apps.monthly_price(bundle, worst["app"]),
                "more": len({f["app"] for f in person["findings"] if f["result"] != "same day"}) - 1}

    lines = [{"app": f["app"], "name": p["name"], "monthly": f["price"]["monthly"], "yearly": f["price"]["yearly"]}
             for p in people for f in p["findings"] if f["result"] == "open" and f["price"]]
    ask, other = apps.unnamed_charges(bundle) if level >= 3 else ([], [])
    return {
        "level": level, "today": TODAY.isoformat(),
        "sentence": sentence(counts, len(checked), len(not_checked), len(people)),
        "counts": counts, "card": card, "people": people, "checked": checked, "not_checked": not_checked,
        "apps": found, "ask_finance": ask, "not_software": other,
        "money": {"monthly": round(sum(x["monthly"] for x in lines), 2), "lines": lines},
    }
