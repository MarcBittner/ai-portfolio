"""Runs every account of every client through today's rules and the rules after the update."""

import csv
import json
from functools import lru_cache
from pathlib import Path

from .etype import EXCEPTION, NEW, assumed, negotiate

DATA = Path(__file__).resolve().parents[2] / "data"
CLIENTS = ("harbor", "pinecrest", "oakline", "riverside", "lakeview", "summit")
UPDATE_DAY = "2027-01-12"
TODAY = "2027-01-04"
WARNINGS_FROM = "2026-01"
NEWER = {"AES256", "AES128", "RC4"}
OLD_ONLY = {"RC4"}
OLD_SYSTEMS = ("2000", "XP", "2003")
NOTE_SAYS_NEW = "uses the newer encryption with the key it already has"
PASSWORD_SPOT = "old service passwords"
DEVICE_SPOT = "devices that are not Windows"
NIGHTS = (UPDATE_DAY, "2027-01-14", "2027-01-19", "2027-01-21", "2027-01-26")
PER_NIGHT = 2
HOLD_UNTIL = "2027-02-26"


def _rows(path: Path) -> list:
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


@lru_cache
def load(key: str) -> dict:
    folder = DATA / key
    info = json.loads((folder / "domain.json").read_text())
    info.update(key=key)
    for name in ("domain_controllers", "accounts", "usage", "keys", "kdc_events", "notes",
                 "trials", "services"):
        info[name] = _rows(folder / f"{name}.csv")
    return info


def _old_system(operating_system: str) -> bool:
    return "Windows" in operating_system and any(v in operating_system for v in OLD_SYSTEMS)


def _offers(source: str, client: dict, accounts: dict) -> set:
    account = accounts.get(source)
    if account and _old_system(account["operatingSystem"]):
        return OLD_ONLY
    # Today the controller gives a newer session key whenever the asking side offers one.
    for line in client["usage"]:
        if line["Source"] == source and line["SessionKey"] == "RC4":
            target = accounts.get(line["Target"])
            if target and not target["msDS-SupportedEncryptionTypes"]:
                return OLD_ONLY
    return NEWER


def _keys(account: dict, client: dict, renewed: bool) -> tuple:
    """(the keys the account has, where that is known from)."""
    if renewed:
        return NEWER, "the password is renewed in this plan"
    for line in client["keys"]:
        if line["Name"] == account["SamAccountName"]:
            return (NEWER if "AES" in line["Keys"] else OLD_ONLY), f"key list: {line['Keys']}"
    if _old_system(account["operatingSystem"]):
        return OLD_ONLY, f"{account['operatingSystem']} cannot make newer keys"
    if account["pwdLastSet"] >= client["aes_since"]:
        return NEWER, "password set after the domain could make newer keys"
    return OLD_ONLY, "password set before the domain could make newer keys"


def _assess(account: dict, client: dict, accounts: dict, choice: int) -> dict:
    name = account["SamAccountName"]
    notes = next(n for n in client["notes"] if n["SamAccountName"] == name)
    says = int(account["msDS-SupportedEncryptionTypes"] or 0) or None
    system = account["operatingSystem"]
    device = bool(system) and "Windows" not in system
    old_password = account["pwdLastSet"] < client["aes_since"]
    hand = client["domain_controllers"][0]["DefaultDomainSupportedEncTypes"]
    # Only where the old password is what would stop it: not where the account or a person by
    # hand has already said which encryption to use.
    renewed = (choice > 1 and account["ObjectClass"] == "user" and old_password
               and not says and not hand)
    keys, keys_from = _keys(account, client, renewed)
    lines = [u for u in client["usage"] if u["Target"] == name]
    askers = sorted({u["Source"] for u in lines})

    failing, new_ticket, outcome = [], False, None
    for source in askers or [""]:
        offers = _offers(source, client, accounts)
        before = negotiate(says, assumed(hand, False), keys, offers)
        after = negotiate(says, assumed(hand, True), keys, offers)
        if None not in before and None in after:
            failing.append(source)
        if outcome is None or source in failing:
            outcome = {"asker": source, "offers": sorted(offers), "before": before,
                       "after": after}
    ticket_after = negotiate(says, assumed(hand, True), keys, NEWER)[0]
    seen_new = any(u["Ticket"].startswith("AES") for u in lines)
    new_ticket = bool(ticket_after) and ticket_after.startswith("AES") and not seen_new

    trial = None
    if failing:
        verdict = "stops"
    elif not lines:
        verdict = "not_seen"
    elif device and new_ticket and NOTE_SAYS_NEW not in notes["MakerNote"]:
        verdict = "not_known"
        result = next((t["Result"] for t in client["trials"] if t["SamAccountName"] == name), None)
        if choice == 3 and result:
            trial = result
            verdict = "works" if result == "works" else "exception"
    else:
        verdict = "works"

    old_asker = [s for s in failing if s in accounts
                 and _old_system(accounts[s]["operatingSystem"])]
    if _old_system(system):
        cause = "old_system"
    elif old_asker:
        cause = "old_asker"
    elif failing and keys == OLD_ONLY:
        cause = "old_password"
    elif verdict in ("not_known", "exception") or trial:
        cause = "device"
    elif failing:
        cause = "asker_old_only"
    else:
        cause = ""

    events = [e for e in client["kdc_events"] if e["Account"] == name]
    return {
        "account": name, "verdict": verdict, "cause": cause, "sentence": notes["WhenItStops"],
        "says": says, "keys": sorted(keys), "keys_from": keys_from, "outcome": outcome,
        "failing": failing, "old_asker": old_asker, "warned": bool(events), "events": events,
        "lines": sorted(lines, key=lambda u: u["Source"] not in failing)[:3],
        "seen_old": any("RC4" in (u["Ticket"], u["SessionKey"]) for u in lines),
        "record": account, "note": notes["MakerNote"], "trial": trial, "device": device,
        "runs_on": [r["RunsOn"] for r in client["services"] if r["SamAccountName"] == name],
        "renewed": renewed,
    }


def _first_step(item: dict) -> str:
    name = item["account"].rstrip("$")
    if item["cause"] == "old_system":
        return f"Replace {name} or cut it off from the domain"
    if item["cause"] == "old_asker":
        old = item["old_asker"][0].rstrip("$")
        return f"Replace {old} or cut it off from the domain"
    if item["cause"] == "old_password":
        return f"Renew the password of {name} and enter it again where it is used"
    if item["verdict"] == "exception":
        return f"Keep the old encryption for {name} only, on its own account"
    return f"Try {name} now: set only this account to the new encryption, test, put it back"


def _client(key: str, choice: int) -> dict:
    client = load(key)
    accounts = {a["SamAccountName"]: a for a in client["accounts"]}
    assessed = [_assess(a, client, accounts, choice) for a in client["accounts"]]
    for item in assessed:
        item["first_step"] = _first_step(item) if item["cause"] else ""
    stops = [a for a in assessed if a["verdict"] == "stops"]
    unknown = [a for a in assessed if a["verdict"] == "not_known"]
    old_machines = [a for a in assessed if a["cause"] == "old_system"]
    if old_machines:
        answer = "Hold"
    elif stops:
        answer = "Fix first"
    elif unknown:
        answer = "Not known"
    else:
        answer = "Go"
    spots = []
    if any(a["record"]["ObjectClass"] == "user" and a["record"]["pwdLastSet"] < client["aes_since"]
           and a["seen_old"] for a in assessed) and answer != "Hold" \
            and not client["domain_controllers"][0]["DefaultDomainSupportedEncTypes"]:
        spots.append(PASSWORD_SPOT)
    if any(a["device"] and a["cause"] == "device" for a in assessed) or (
            choice < 3 and unknown):
        spots.append(DEVICE_SPOT)
    return {
        "key": key, "name": client["name"], "domain": client["domain"], "answer": answer,
        "accounts": assessed, "stops": stops, "unknown": unknown,
        "exceptions": [a for a in assessed if a["verdict"] == "exception"],
        "not_seen": sum(a["verdict"] == "not_seen" for a in assessed),
        "warnings_possible": any(d["LastUpdate"] >= WARNINGS_FROM
                                 for d in client["domain_controllers"]),
        "controllers": client["domain_controllers"], "log_days": client["log_days"],
        "hand_value": client["domain_controllers"][0]["DefaultDomainSupportedEncTypes"],
        "weak_spots": spots,
    }


def _waves(clients: dict) -> list:
    """Smallest risk first, and never two clients with the same weak spot on one night."""
    ready = sorted((c for c in clients.values() if c["answer"] == "Go"),
                   key=lambda c: (c["risk"], c["name"]))
    waves = []
    for client in ready:
        spots = set(client["weak_spots"])
        # A client never goes before one with a smaller risk.
        start = waves.index(waves[-1]) if waves else 0
        for wave in waves[start:]:
            if len(wave["clients"]) < PER_NIGHT and not spots & wave["spots"]:
                break
        else:
            wave = {"date": NIGHTS[len(waves)], "clients": [], "spots": set()}
            waves.append(wave)
        wave["clients"].append(client["key"])
        wave["spots"] |= spots
    return [{"date": w["date"], "clients": w["clients"]} for w in waves]


def _run(choice: int) -> dict:
    clients = {key: _client(key, choice) for key in CLIENTS}
    base = clients if choice == 1 else {key: _client(key, 1) for key in CLIENTS}
    for key, client in clients.items():
        # What made a client risky stays its weak spot after the fix: that is where to watch.
        client["weak_spots"] = base[key]["weak_spots"]
        client["risk"] = len(base[key]["stops"]) + len(base[key]["unknown"])
    everyone = [a for c in clients.values() for a in c["accounts"]]
    stops = [a for a in everyone if a["verdict"] == "stops"]
    count = {name: sum(c["answer"] == name for c in clients.values())
             for name in ("Go", "Fix first", "Not known", "Hold")}
    waves = _waves(clients) if choice == 3 else []
    return {
        "choice": choice, "clients": clients, "waves": waves,
        "summary": {
            "ready": count["Go"], "fix_first": count["Fix first"],
            "unknown_clients": count["Not known"], "hold": count["Hold"],
            "stop_clients": sum(bool(c["stops"]) for c in clients.values()),
            "things": len(stops), "silent": sum(not a["warned"] for a in stops),
            "exceptions": sum(a["verdict"] == "exception" for a in everyone),
            "unknown_things": sum(a["verdict"] == "not_known" for a in everyone),
            "seen_old": sum(a["seen_old"] for a in everyone),
            "seen_old_stops": sum(a["seen_old"] for a in stops),
            "no_warning_clients": sum(not c["warnings_possible"] for c in clients.values()),
            "accounts": len(everyone),
        },
    }


def check(choice: int) -> dict:
    if choice not in (1, 2, 3):
        raise ValueError("choice must be 1, 2 or 3")
    return _run(choice)


__all__ = ["check", "load", "CLIENTS", "EXCEPTION", "NEW"]
