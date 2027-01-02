"""Turns a run into the words on the page. Nothing here decides an answer."""

from datetime import date
from functools import lru_cache

from .engine import HOLD_UNTIL, check, load
from .powershell import changed, item_lines, scripts
from .score import score

KB = ("Microsoft, KB 5073381", "https://support.microsoft.com/en-us/kb/5073381")
DETECT = ("Microsoft Learn, detect and remediate RC4",
          "https://learn.microsoft.com/en-us/windows-server/security/kerberos/"
          "detect-remediate-rc4-kerberos")
RULES = {
    "old_password": (
        "The password was set before this domain could make the newer keys, so the account has "
        "only the old ones. After the update the controller assumes the newer encryption and "
        "cannot write a ticket for it. A new password makes the newer keys.", DETECT),
    "old_asker": (
        "Windows Server 2003 knows only the old encryption. When it asks for a service, the key "
        "for that conversation must be newer after the update, and they share none. An exception "
        "on its own account covers sign-ins to it, not its requests to others.", DETECT),
    "old_system": (
        "Windows Server 2003 is the last Windows without the newer encryption. No password "
        "change gives it newer keys.", DETECT),
    "device": (
        "This device is not Windows and keeps its own copy of its key. The directory can look "
        "right and the controller will write a new kind of ticket without an error, so a failure "
        "shows only at the device, with no warning first. An empty log proves nothing here.", KB),
    "asker_old_only": ("The asking side offers only the old encryption.", KB),
}
EXCEPTION_RULE = (
    "The value 0x24 on one account keeps the old encryption for its ticket and allows the newer "
    "one for the conversation key. It touches no other account. The value is the one KB 5073381 "
    "gives for a single account; its bits are read as the protocol specification MS-KILE "
    "defines them.", KB)
SAY = {
    "Go": "We will install the monthly Windows updates on your servers; you should notice nothing.",
    "spot": "We will install the monthly Windows updates on your servers; if a program or device "
            "stops working the next morning, call us and we will put it right.",
}


def day(text: str) -> str:
    value = date.fromisoformat(text[:10])
    return f"{value:%a} {value.day} {value:%b}"


def many(number: int, word: str) -> str:
    return f"{number} {word}{'' if number == 1 else 's'}"


def _log_line(line: dict) -> str:
    session = line["SessionKey"] or "(this controller writes no session key field)"
    return (f"{line['Time']}  {line['MachineName']}  {line['Source']} -> {line['Target']}  "
            f"ticket {line['Ticket']}  session key {session}")


def _pair(pair: tuple) -> str:
    return (f"ticket {pair[0] or 'refused'}, conversation key {pair[1] or 'refused'}")


def _facts(item: dict, client: dict) -> list:
    says = item["says"]
    outcome = item["outcome"]
    hand = client["hand_value"]
    assumed = f"{hand}, set by hand" if hand else "0x27 today, 0x18 after the update"
    return [
        ["The account says", f"0x{says:02X}" if says else "nothing"],
        ["The controller assumes", assumed if not says else "not needed: the account says"],
        ["Keys the account has", f"{', '.join(item['keys'])} ({item['keys_from']})"],
        ["The asking side offers", ", ".join(outcome["offers"])
         + (f" ({outcome['asker']})" if outcome["asker"] else " (nobody seen asking)")],
        ["With today's rules", _pair(outcome["before"])],
        ["After the update", _pair(outcome["after"])],
    ]


def _warning(item: dict, client: dict) -> str:
    if item["warned"]:
        return "Warning in the log"
    if not client["warnings_possible"]:
        return "No warning: these controllers cannot write one"
    return "No warning"


def _item(item: dict, client: dict) -> dict:
    exception = item["verdict"] == "exception"
    text, source = EXCEPTION_RULE if exception else RULES[item["cause"]]
    logs = [_log_line(line) for line in item["lines"]]
    if not logs:
        logs = [f"No line in the log. This log holds {client['log_days']} days only."]
    events = [f"{e['Time']}  {e['MachineName']}  event {e['Id']} for {e['Account']}, asked by "
              f"{e['Client']}" for e in item["events"]]
    record = item["record"]
    account = (f"{record['SamAccountName']}; {record['ObjectClass']}; "
               f"{record['operatingSystem'] or 'no operating system'}; "
               f"says {record['msDS-SupportedEncryptionTypes'] or 'nothing'}; "
               f"password set {record['pwdLastSet']}; {record['servicePrincipalName']}")
    notes = []
    if item["note"]:
        notes.append(item["note"])
    if item["trial"]:
        result = "it worked" if item["trial"] == "works" else "it failed"
        notes.append(f"Made-up trial result: set to the new encryption alone, {result}.")
    if item["verdict"] == "not_known":
        notes.append("The exports cannot tell. One trial settles it, before the update: set this "
                     "one account to the new encryption, use it, and put the value back if it "
                     "fails.")
    sentence = item["sentence"]
    if item["verdict"] == "not_known":
        sentence = f"Not known: {sentence[0].lower()}{sentence[1:]}?"
    if exception:
        sentence = (f"{item['account'].rstrip('$')} keeps the old encryption, by an exception "
                    "on its own account")
    return {
        "account": item["account"].rstrip("$"), "verdict": item["verdict"],
        "sentence": sentence, "warning": _warning(item, client), "first": item["first_step"],
        "silent": item["verdict"] == "stops" and not item["warned"],
        "proof": {"facts": _facts(item, client), "logs": logs, "events": events,
                  "account": account, "rule": text, "source": {"name": source[0], "url": source[1]},
                  "notes": notes, "powershell": item_lines(item)},
    }


def _warning_column(client: dict, items: list) -> str:
    stops = [i for i in client["stops"]]
    if not client["warnings_possible"]:
        return "Controllers too old to write warnings: the empty log counts for nothing"
    if not items:
        return "Nothing stops"
    warned = sum(i["warned"] for i in stops)
    if not stops:
        return "No warning"
    return f"Warned: {warned} of {len(stops)}"


def _prepare(client: dict, choice: int) -> list:
    """What the plan writes to before the night, in words."""
    done = changed(client, choice)
    out = []
    renew = [i["account"] for i, kind in done if kind == "renew"]
    if renew:
        out.append(f"Renew the passwords of {', '.join(renew)}")
    tried = [a["account"].rstrip("$") for a in client["accounts"] if a["trial"]]
    if tried:
        out.append(f"Try {', '.join(tried)} on the new encryption, one at a time")
    kept = [a["account"].rstrip("$") for a in client["exceptions"]]
    if kept:
        out.append(f"Set the exception on {', '.join(kept)} only")
    return out


def _first(client: dict, items: list, night: str, choice: int) -> list:
    if client["answer"] == "Hold":
        return [f"Keep this update off this client's domain controllers until {day(HOLD_UNTIL)}",
                *dict.fromkeys(i["first"] for i in items if i["verdict"] == "stops")]
    install = f"Install the update on {night}" if night else "Install the update"
    if night:
        return [*_prepare(client, choice), install]
    steps = [*_prepare(client, choice), *dict.fromkeys(i["first"] for i in items)]
    return steps if items else [*steps, install]


def _notes(client: dict) -> list:
    notes = []
    if client["log_days"] < 30:
        notes.append(f"This log holds {client['log_days']} days only: what runs monthly is "
                     "not in it.")
    if client["hand_value"]:
        notes.append(f"Somebody set the assumed value by hand ({client['hand_value']}). The update "
                     "changes nothing here, and the domain stays weak until the value is removed.")
    updates = sorted({c["LastUpdate"] for c in client["controllers"]})
    if len(updates) > 1:
        notes.append(f"Its controllers were last updated in different months: "
                     f"{', '.join(updates)}. Only those from January 2026 on write warnings.")
    if client["not_seen"]:
        notes.append(f"{many(client['not_seen'], 'account')} not seen in the log: not counted "
                     "as fine.")
    return notes


def _hold(client: dict) -> dict | None:
    if client["answer"] != "Hold":
        return None
    return {
        "cost": "While on hold, this client's domain controllers also go without the newer "
                "security updates.",
        "until": f"The hold ends {day(HOLD_UNTIL)}. Owner: the account engineer for this client.",
        "last_resort": "Last resort, a decision for a person, never taken by this tool: a "
                       "domain-wide value that keeps the old encryption for everybody. Its price: "
                       "every account in the domain stays open to the weakness.",
        "source": {"name": KB[0], "url": KB[1]},
    }


def _headline(s: dict, waves: list) -> str:
    if waves:
        text = f"{many(s['ready'], 'client')} are ready in {many(len(waves), 'wave')}."
        if s["hold"]:
            text += (f" {s['hold']} stays on hold: {many(s['things'], 'thing')} would still stop "
                     f"there, {s['silent']} of them with no warning.")
        return text
    text = f"{many(s['ready'], 'client')} can take the update."
    if s["stop_clients"]:
        text += (f" At {s['stop_clients']} something stops: {many(s['things'], 'thing')}, and "
                 f"{s['silent']} of them gave no warning.")
    if s["unknown_clients"]:
        text += f" {s['unknown_clients']} cannot be told yet."
    return text


def _alarms(s: dict) -> str:
    text = (f"{s['seen_old']} accounts were seen using the old encryption. "
            f"Only {s['seen_old_stops']} of them stop.")
    unseen = s["things"] - s["seen_old_stops"]
    if unseen:
        text += f" {unseen} more would stop that the log never showed in use."
    return text


def _compare(before: dict, now: dict, waves: list) -> str:
    text = f"Before: {many(before['ready'], 'client')} ready, {before['things']} things stop. Now: "
    if waves:
        parts = [f"{now['ready']} ready in {len(waves)} waves", f"{now['hold']} on hold",
                 many(now["exceptions"], "exception")]
    else:
        parts = [f"{now['ready']} ready", f"{many(now['things'], 'thing')} stop",
                 f"{now['unknown_clients']} not known", f"{now['hold']} on hold"]
    return text + ", ".join(parts) + "."


def _plan(run: dict) -> list:
    plan = []
    for number, wave in enumerate(run["waves"], 1):
        for key in wave["clients"]:
            client = run["clients"][key]
            written = scripts(client, run["choice"])
            plan.append({
                "wave": number, "night": day(wave["date"]), "client": client["name"],
                "who": f"The account engineer for {client['name']}",
                "first": _prepare(client, run["choice"]) or ["Nothing to prepare"],
                "say": SAY["spot"] if client["weak_spots"] else SAY["Go"],
                "check": (f"{day(_next(wave['date']))}: run the check script, then ask the "
                          "client's contact to use what depends on these accounts") if written else
                         (f"{day(_next(wave['date']))}: look for events 201 to 209 and ask the "
                          "client's contact"),
                "back": ("The saved value of the one account that fails (undo script). The update "
                         "stays on.") if written else
                        "Set the one account that fails to 0x24. The update stays on.",
            })
    return plan


def _next(text: str) -> str:
    return date.fromordinal(date.fromisoformat(text).toordinal() + 1).isoformat()


@lru_cache
def view(choice: int) -> dict:
    run, base = check(choice), check(1)
    nights = {key: day(w["date"]) for w in run["waves"] for key in w["clients"]}
    rows = []
    for key, client in run["clients"].items():
        found = client["stops"] + client["unknown"] + client["exceptions"]
        items = [_item(i, client) for i in found]
        night = nights.get(key, "")
        rows.append({
            "name": client["name"], "domain": client["domain"], "answer": client["answer"],
            "night": night, "items": items, "warning": _warning_column(client, items),
            "first": _first(client, items, night, choice), "notes": _notes(client),
            "hold": _hold(client), "scripts": scripts(client, choice),
            "accounts": len(client["accounts"]),
        })
    s, key = run["summary"], score(base)
    quiet = (f"Against answers written down before the checker, on the first choice "
             f"({key['accounts']} accounts and devices): wrong \"stops\" {key['wrong_stops']}, "
             f"wrong \"fine\" {key['wrong_fine']}, wrong \"not known\" {key['wrong_not_known']}.")
    if key["wrong"]:
        quiet += " Still wrong: " + "; ".join(key["wrong"])
    return {
        "choice": choice, "rows": rows, "headline": _headline(s, run["waves"]),
        "compare": _compare(base["summary"], s, run["waves"]) if choice > 1 else "",
        "alarms": _alarms(s),
        "quiet": quiet, "plan": _plan(run),
    }


def loaded() -> str:
    accounts = sum(len(load(k)["accounts"]) for k in check(1)["clients"])
    return f"Loaded: the exports of 6 client domains, {accounts} accounts and devices."
