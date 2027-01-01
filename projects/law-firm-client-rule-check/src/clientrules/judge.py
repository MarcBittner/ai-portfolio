"""Holds each rule that was read against the firm's controls and its suppliers' contracts."""

import calendar
import copy
import json
from datetime import date
from pathlib import Path

from . import docx, reader

DATA = Path(__file__).parent / "data"
RULES_FILE = DATA / "client-rules.docx"
MET, NOT_MET, OLD, UNKNOWN = "met", "not_met", "old_proof", "cannot_tell"

TITLES = {
    "notice": "Tell the client about a break-in",
    "delete": "Delete the client's information after a matter ends",
    "audit_report": "Independent auditor's report on security",
    "mfa": "Sign in with a second factor",
    "devices": "Encrypted laptops and phones",
    "encrypt_transit": "Encryption while information is sent",
    "encrypt_rest": "Encryption where information is stored",
    "location": "Where information is stored",
    "sub_list": "A list of suppliers",
    "sub_terms": "Suppliers bound to confidentiality",
    "training": "Security training",
    "screening": "Background checks",
    "patching": "Fixing critical software flaws",
    "incident_test": "Rehearsing a break-in",
    "pentest": "Outside test for weaknesses",
    "logs": "Keeping sign-in records",
    "leaver": "Removing a leaver's access",
    "ai": "Client papers and generative AI tools",
}


def load_facts() -> dict:
    return json.loads((DATA / "firm.json").read_text())


def client_paragraphs() -> list[str]:
    return docx.read(RULES_FILE.read_bytes())


def day(iso: str) -> date:
    return date.fromisoformat(iso)


def nice(value: str | date) -> str:
    d = day(value) if isinstance(value, str) else value
    return f"{d.day} {d:%B %Y}"


def add_months(d: date, months: int) -> date:
    year, month = divmod(d.year * 12 + d.month - 1 + months, 12)
    return date(year, month + 1, min(d.day, calendar.monthrange(year, month + 1)[1]))


def ticked_suppliers(facts: dict, ticked: list[str]) -> list[str]:
    """Known suppliers in the firm's order, with the ones that cannot be taken off."""
    return [k for k, s in facts["suppliers"].items() if k in ticked or s["locked"]]


def _names(facts: dict, ids: list[str]) -> str:
    names = [facts["suppliers"][i]["name"] for i in ids]
    return " and ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)


def _result(status: str, reason: str, control: str, proof: list[tuple[str, str]], depends=(), causes=(), **more) -> dict:
    return {"status": status, "reason": reason, "control": control,
            "proof": [{"label": label, "date": nice(when)} for label, when in proof],
            "depends": list(depends), "causes": list(causes), "wording": "", "by": None, "chain": [], **more}


def _simple(ok: bool, yes: str, no: str, control: str, proof, depends=(), causes=()) -> dict:
    return _result(MET if ok else NOT_MET, yes if ok else no, control, proof, depends, causes if not ok else ())


def _latest(facts: dict, ids: list[str], key: str = "renewal") -> str | None:
    dates = [facts["suppliers"][i][key] for i in ids if facts["suppliers"][i][key]]
    return max(dates) if dates else None


def _notice(v, facts, ids):
    firm, limit = facts["firm"], v["hours"]
    own = firm["notice_hours"]
    control = f"The incident plan tells the client within {own} hours after the firm learns of a break-in."
    proof = [("Incident response plan", facts["proof_dates"]["notice"])]
    if v["clock"] == "own":
        return _simple(own <= limit, f"The firm's own {own} hours are inside the {limit} hours.",
                       f"The firm's plan allows {own} hours and the client allows {limit}.", control, proof)
    chain, failing = [], []
    for key in ids:
        s = facts["suppliers"][key]
        hours = s["notice_hours"]
        total = None if hours is None else hours + own
        ok = total is not None and total <= limit
        chain.append({"supplier": key, "name": s["name"], "contract": hours, "firm": own, "total": total,
                      "limit": limit, "ok": ok})
        if not ok:
            failing.append(key)
        proof.append((f"{s['name']} contract, renews {nice(s['renewal'])}", s["last_review"]))
    if own > limit:
        status, reason = NOT_MET, f"The firm's own {own} hours are already more than the {limit} hours."
    elif failing:
        worst = [c for c in chain if not c["ok"]]
        status = NOT_MET
        reason = "; ".join(
            f"{c['name']} has {c['contract']} hours to tell the firm, so the client hears after "
            f"{c['contract']} + {own} = {c['total']} hours, not {limit}" if c["total"] is not None
            else f"{c['name']}'s contract names no hours at all" for c in worst) + "."
    else:
        status, reason = MET, f"Every supplier's hours plus the firm's {own} stay within {limit} hours."
    out = _result(status, reason, control, proof, ids, failing, chain=chain)
    if status == NOT_MET and failing and own <= limit:
        totals = [c["total"] for c in chain if c["total"] is not None]
        later = f"within {max(totals)} hours" if totals else "as soon as we hear of it"
        out["wording"] = (f"We will tell you within {own} hours after we learn of a break-in. Where it starts at a "
                          f"supplier of ours, you will hear {later} of the supplier finding it.")
        out["by"] = _latest(facts, failing)
    return out


def _delete(v, facts, ids):
    firm, limit = facts["firm"], v["days"]
    live = firm["live_delete_days"]
    slow_live = [k for k in ids if k != "backup" and facts["suppliers"][k]["delete_days"] > limit]
    keeps = facts["suppliers"]["backup"]["delete_days"] if "backup" in ids else 0
    control = f"Live copies are deleted within {live} days after a matter ends."
    if keeps:
        control += f" The backup overwrites its copies after {keeps} days."
    proof = [("Retention schedule", facts["proof_dates"]["delete"])]
    if "backup" in ids:
        proof.append(("Backup contract", facts["suppliers"]["backup"]["last_review"]))
    depends = ids
    if live > limit or slow_live:
        why = (f"The firm keeps live copies {live} days, longer than {limit}." if live > limit
               else f"{_names(facts, slow_live)} keeps copies longer than {limit} days.")
        return _result(NOT_MET, why, control, proof, depends, slow_live, by=_latest(facts, slow_live))
    if keeps <= limit or v["backups"] == "excluded":
        return _result(MET, f"Every copy that counts is gone within {limit} days.", control, proof, depends)
    if v["backups"] == "unsaid":
        return _result(UNKNOWN, f"Live copies go in time but the backup keeps {keeps} days, and the rule does not "
                       "say whether backups count.", control, proof, depends)
    out = _result(NOT_MET, f"The backup keeps a copy for {keeps} days and the client wants backups gone within "
                  f"{limit}; no choice of supplier on this page changes that.", control, proof, depends, ["backup"],
                  by=facts["suppliers"]["backup"]["renewal"])
    out["wording"] = (f"We will delete live copies within {limit} days after the matter ends; backup copies are "
                      f"overwritten within {keeps} days and are not read in between.")
    return out


def _audit_report(v, facts, ids):
    today, months = day(facts["today"]), v["months"]
    storing = [k for k in ids if facts["suppliers"][k]["stores_documents"]]
    holders = [(None, "The firm", facts["firm"]["report_period_end"])]
    holders += [(k, facts["suppliers"][k]["name"], facts["suppliers"][k]["report_period_end"]) for k in storing]
    missing = [h for h in holders if not h[2]]
    old = [h for h in holders if h[2] and add_months(day(h[2]), months) < today]
    proof = [(f"{name}: auditor's report, period ended", end) for _, name, end in holders if end]
    control = "The firm and each supplier that stores documents show an independent auditor's report."
    if missing:
        who = [h[0] for h in missing if h[0]]
        return _result(NOT_MET, f"{missing[0][1]} has no independent auditor's report.", control, proof, storing,
                       who, by=_latest(facts, who))
    if old:
        key, name, end = old[0]
        supplier = facts["suppliers"].get(key, {})
        reason = (f"{name}'s report covers a period that ended {nice(end)}, more than {months} months before "
                  f"{nice(today)}")
        if supplier.get("report_issued"):
            reason += f"; it was issued on {nice(supplier['report_issued'])}, which is not the date to count from"
        if supplier.get("letter_until"):
            reason += (f", and the letter from its own managers up to {nice(supplier['letter_until'])} is no "
                       "auditor's test")
        out = _result(OLD, reason + ".", control, proof, storing, [h[0] for h in old if h[0]])
        if supplier.get("next_report"):
            out["by"] = supplier["next_report"]
            out["wording"] = (f"The auditor's report of our {name.lower()} covers a period that ended {nice(end)}. "
                              f"We will send the next one, expected by {nice(supplier['next_report'])}.")
        return out
    return _result(MET, f"Every report covers a period that ended within the last {months} months.", control, proof,
                   storing)


def signin_policies(facts: dict) -> dict:
    """Reads the export in the form of Microsoft Graph conditionalAccessPolicy."""
    export = facts["signin"]
    counted, ignored, left_out = [], [], None
    for policy in export["policies"]:
        grant = policy.get("grantControls") or {}
        controls = grant.get("builtInControls") or []
        conditions = policy["conditions"]
        users, apps = conditions["users"], conditions["applications"]
        demands = "mfa" in controls and (controls == ["mfa"] or grant.get("operator") == "AND")
        narrowed = apps.get("excludeApplications") or users.get("excludeRoles") or any(
            conditions.get(k) for k in ("locations", "platforms", "signInRiskLevels", "userRiskLevels"))
        if policy["state"] == "enabledForReportingButNotEnforced":
            ignored.append(f"\"{policy['displayName']}\" only reports and blocks nobody, so it is not counted.")
        elif policy["state"] != "enabled":
            ignored.append(f"\"{policy['displayName']}\" is switched off.")
        elif demands and not narrowed and "All" in users["includeUsers"] and "All" in apps["includeApplications"]:
            excluded = users.get("excludeUsers", []) + users.get("excludeGroups", [])
            counted.append(policy["displayName"])
            if left_out is None or len(excluded) < len(left_out):
                left_out = excluded
        else:
            ignored.append(f"\"{policy['displayName']}\" does not demand a second factor from everyone.")
    names = [export["directory"].get(i, "an account missing from the directory") for i in left_out or []]
    others = [i for i in left_out or [] if i not in export["emergency_accounts"]]
    return {"counted": counted, "ignored": ignored, "excluded": names, "others": others}


def _mfa(v, facts, ids):
    found = signin_policies(facts)
    proof = [("Sign-in policy export", facts["proof_dates"]["signin_export"])]
    control = (f"Enforced policy: \"{found['counted'][0]}\"." if found["counted"]
               else "No enforced policy demands a second factor from everyone.")
    control = " ".join([control, *found["ignored"]])
    without = [k for k in ids if not facts["suppliers"][k]["staff_mfa"]]
    left_out = " and ".join(found["excluded"])
    if not found["counted"]:
        return _result(NOT_MET, "No enforced policy covers everyone; a policy that only reports protects nothing.",
                       control, proof, ids)
    if without:
        return _result(NOT_MET, f"{_names(facts, without)} does not require a second factor from its staff.", control,
                       proof, ids, without, by=_latest(facts, without))
    if found["others"]:
        return _result(NOT_MET, f"{left_out} can sign in without a second factor, and not only emergency accounts.",
                       control, proof, ids)
    if v["phishing_resistant"]:
        return _result(NOT_MET, "The policy accepts any second factor; it does not demand a phishing-resistant one.",
                       control, proof, ids)
    if found["excluded"] and v["exceptions"] == "none":
        return _result(NOT_MET, f"The client allows no exceptions and the policy leaves out {left_out}.", control,
                       proof, ids)
    if found["excluded"] and v["exceptions"] == "unsaid":
        return _result(UNKNOWN, f"The policy leaves out {left_out}; the rule does not say whether that is allowed.",
                       control, proof, ids)
    tail = f" except {left_out}, which the rule allows" if left_out else ""
    return _result(MET, f"An enforced policy demands a second factor from everyone{tail}.", control, proof, ids)


def _ai(v, facts, ids):
    tools = [k for k in ids if facts["suppliers"][k]["generative_ai"]]
    consent = facts["firm"]["ai_consent"]
    control = "No client papers go into a generative AI tool without the client's written consent."
    proof = [("AI tool register", facts["proof_dates"]["ai"])]
    if tools and not consent:
        return _result(NOT_MET, f"The {_names(facts, tools)} works on this client's matters and the client has not "
                       "consented in writing, whatever the tool's contract says.", control, proof, tools, tools,
                       by=_latest(facts, tools))
    return _result(MET, "Written consent is on file." if tools else
                   "No generative AI tool works on this client's matters.", control, proof, tools)


def _location(v, facts, ids):
    place = v["place"]
    firm_ok = facts["firm"]["location"].lower() == place
    abroad = [k for k in ids if facts["suppliers"][k]["location"].lower() != place]
    control = f"The firm keeps client information in the {facts['firm']['location']}."
    proof = [("Supplier register with storage places", facts["proof_dates"]["location"])]
    why = (f"The firm stores in the {facts['firm']['location']}, not only in the {place.title()}." if not firm_ok else
           f"{_names(facts, abroad) if abroad else ''} works {facts['suppliers'][abroad[0]]['location']}."
           if abroad else "")
    return _result(NOT_MET if why else MET, why or "The firm and every ticked supplier store and handle it there.",
                   control, proof, ids, abroad, by=_latest(facts, abroad))


def _frequency(fact: str, what: str):
    def judge(v, facts, ids):
        done = facts["firm"][fact]
        ok = add_months(day(done), v["months"]) >= day(facts["today"])
        return _simple(ok, f"Last done on {nice(done)}, within {v['months']} months.",
                       f"Last done on {nice(done)}, longer than {v['months']} months ago.",
                       f"{what} is scheduled and recorded.", [(f"{what} record", done)])

    return judge


def _devices(v, facts, ids):
    return _simple(facts["firm"]["device_encryption"], "Every listed laptop and phone is encrypted.",
                   "Not every laptop and phone is encrypted.", "Device management encrypts laptops and phones.",
                   [("Device report", facts["proof_dates"]["devices"])])


def _encrypt_transit(v, facts, ids):
    have = facts["firm"]["tls"]
    return _simple(have >= v["tls"], f"Connections use TLS {have} or later.",
                   f"Connections allow TLS {have}; the client asks for {v['tls']}.",
                   f"Information is sent only with TLS {have} or later.",
                   [("Connection settings", facts["proof_dates"]["encrypt_transit"])])


def _encrypt_rest(v, facts, ids):
    have = facts["firm"]["aes_bits"]
    return _simple(have >= v["bits"], f"Stored information is encrypted with AES, {have} bit keys.",
                   f"The keys have {have} bits; the client asks for {v['bits']}.",
                   f"Stored information is encrypted with AES, {have} bit keys.",
                   [("Storage settings", facts["proof_dates"]["encrypt_rest"])])


def _sub_list(v, facts, ids):
    return _simple(True, "The supplier register is kept and can be handed over.", "",
                   "The supplier register lists who handles what.",
                   [("Supplier register", facts["firm"]["register_date"])])


def _sub_terms(v, facts, ids):
    loose = [k for k in ids if not facts["suppliers"][k]["confidentiality"]]
    return _simple(not loose, "Every ticked supplier's contract holds a confidentiality clause.",
                   f"{_names(facts, loose) if loose else ''} has no confidentiality clause.",
                   "Suppliers sign a confidentiality clause.",
                   [(f"{facts['suppliers'][k]['name']} contract", facts["suppliers"][k]["last_review"]) for k in ids],
                   ids, loose)


def _screening(v, facts, ids):
    return _simple(facts["firm"]["screening"], "Everyone is checked before access is given.",
                   "Background checks are not done for everyone.", "Background check before first access.",
                   [("HR record of checks", facts["proof_dates"]["screening"])])


def _patching(v, facts, ids):
    have = facts["firm"]["patch_days"]
    return _simple(have <= v["days"], f"Critical fixes are installed within {have} days.",
                   f"The firm allows {have} days; the client allows {v['days']}.",
                   f"Critical fixes are installed within {have} days.",
                   [("Patch report", facts["proof_dates"]["patching"])])


def _logs(v, facts, ids):
    have = facts["firm"]["log_months"]
    return _simple(have >= v["months"], f"Records are kept {have} months.",
                   f"Records are kept {have} months; the client asks for {v['months']}.",
                   f"Sign-in and file records are kept {have} months.",
                   [("Log retention setting", facts["proof_dates"]["logs"])])


def _leaver(v, facts, ids):
    have = facts["firm"]["leaver_hours"]
    return _simple(have <= v["hours"], f"Access is removed within {have} hours.",
                   f"The firm allows {have} hours; the client allows {v['hours']}.",
                   f"A leaver's accounts are closed within {have} hours.",
                   [("Sample of leaver tickets", facts["proof_dates"]["leaver"])])


JUDGES = {
    "notice": _notice, "delete": _delete, "audit_report": _audit_report, "mfa": _mfa, "ai": _ai,
    "location": _location, "devices": _devices, "encrypt_transit": _encrypt_transit,
    "encrypt_rest": _encrypt_rest, "sub_list": _sub_list, "sub_terms": _sub_terms, "screening": _screening,
    "patching": _patching, "logs": _logs, "leaver": _leaver,
    "training": _frequency("training_date", "Security training"),
    "incident_test": _frequency("incident_test_date", "The break-in rehearsal"),
    "pentest": _frequency("pentest_date", "The outside weakness test"),
}


def _combine(group: list[dict], doc: dict) -> dict:
    """Rules on one subject: the same values are one rule; differing ones need the client's order of precedence."""
    main = group[0]
    if len(group) == 1:
        return {**main, "quotes": [{"number": main["number"], "text": main["quote"]}]}
    out = {**main, "reading": list(main["reading"]),
           "quotes": [{"number": r["number"], "text": r["quote"]} for r in group]}
    if all(r["values"] == main["values"] for r in group):
        return out
    annex = [r for r in group if r["number"].startswith("A")]
    body = [r for r in group if not r["number"].startswith("A")]
    winner = None
    if doc["precedence"] == "annex" and len(annex) == 1:
        winner = annex[0]
    elif doc["precedence"] == "body" and len(body) == 1:
        winner = body[0]
    elif doc["precedence"] == "strict":
        key = next((k for k in ("hours", "days", "months") if k in main["values"]), None)
        same_rest = len({json.dumps({**r["values"], key: 0}, sort_keys=True) for r in group}) == 1
        if key and same_rest:
            # A longer look-back is the weaker demand for ages, the stronger one for records.
            pick = max if main["topic"] == "logs" else min
            winner = pick(group, key=lambda r: r["values"][key])
    if winner is None:
        return {**out, "topic": None,
                "why_unknown": "The rules give two different answers and do not say which one wins."}
    out["values"] = winner["values"]
    out["quote"] = winner["quote"]
    out["reading"] = [*winner["reading"],
                      f"Two numbers for one subject: {winner['number']} counts, because the client writes: "
                      f"\"{doc['precedence_quote']}\""]
    return out


def run(paragraphs: list[str], facts: dict, ticked: list[str], firm_only: bool = False) -> dict:
    doc = reader.read_document(paragraphs)
    ids = [] if firm_only else ticked_suppliers(facts, ticked)
    groups, set_aside = {}, []
    for index, rule in enumerate(doc["rules"]):
        if rule["force"] == "wish":
            set_aside.append({"number": rule["number"], "quote": rule["quote"], "reason": rule["reading"][0]})
        elif rule["condition"] == "patient" and not facts["matter"]["patient_data"]:
            set_aside.append({"number": rule["number"], "quote": rule["quote"],
                              "reason": "It binds only work with patient health information, and the firm's matter "
                                        "list shows none for this client."})
        elif rule["condition"] == "patient":
            groups[index] = [{**rule, "why_unknown": "It binds work with patient data, which this matter holds."}]
        else:
            groups.setdefault(rule["topic"] or index, []).append(rule)
    rules = []
    for group in groups.values():
        rule = _combine(group, doc)
        topic = rule["topic"]
        if topic:
            judged = JUDGES[topic](rule["values"], facts, ids)
        else:
            judged = _result(UNKNOWN, f"{rule['why_unknown']} Read this one yourself.", "Not compared.", [])
        reading = rule["reading"]
        if doc["definition"] and topic == "notice":
            reading = [f"The client writes: \"{doc['definition']}\"", *reading]
        rules.append({"number": rule["number"], "topic": topic, "title": TITLES.get(topic, "Read this one yourself"),
                      "quotes": rule["quotes"], "reading": reading, "supplier_only": False, "values": rule["values"],
                      "duty": rule["quote"], **judged})
    if not firm_only:
        alone = {r["number"]: r["status"] for r in run(paragraphs, facts, [], firm_only=True)["rules"]}
        for r in rules:
            r["supplier_only"] = r["status"] == NOT_MET and alone.get(r["number"]) == MET
    summary = {s: sum(r["status"] == s for r in rules) for s in (MET, NOT_MET, OLD, UNKNOWN)}
    return {"rules": rules, "set_aside": set_aside, "summary": summary, "ticked": ids}


def patched(facts: dict, changes: dict) -> dict:
    out = copy.deepcopy(facts)
    for path, value in changes.items():
        *parents, last = path.split(".")
        node = out
        for key in parents:
            node = node[int(key)] if isinstance(node, list) else node[key]
        node[last] = value
    return out


def _tally(pairs: list[dict], facts: dict) -> dict:
    out = {"pairs": len(pairs), "right": 0, "called_met_but_not": 0, "to_person": 0, "not_met": 0,
           "only_from_supplier": 0, "misses": []}
    for pair in pairs:
        result = run(pair["paragraphs"], patched(facts, pair.get("firm", {})), pair.get("ticked", facts["ticked"]))
        statuses = [r["status"] for r in result["rules"]]
        got = next((s for s in (UNKNOWN, NOT_MET, OLD, MET) if s in statuses), "set_aside")
        out["right"] += got == pair["expected"]
        out["called_met_but_not"] += got == MET and pair["expected"] != MET
        out["to_person"] += got == UNKNOWN
        out["not_met"] += got == NOT_MET
        out["only_from_supplier"] += any(r["supplier_only"] for r in result["rules"])
        if got != pair["expected"]:
            out["misses"].append({"title": pair["title"], "words": pair["paragraphs"], "right_answer": pair["expected"],
                                  "reader_said": got})
    return out


def count() -> dict:
    facts = load_facts()
    tuned = json.loads((DATA / "pairs_dev.json").read_text())
    apart = json.loads((DATA / "pairs_apart.json").read_text())
    return {"tuned": _tally(tuned, facts), "apart": _tally(apart, facts), "all": _tally(tuned + apart, facts)}
