"""One made-up day of a multi-tenant learning platform, replayed against three detections."""

from itertools import product

HOME = "Alder Freight"
OTHERS = ["Harbor Clinic", "Juniper Schools", "Cobalt Credit Union"]
NEXT_DAY = 960  # minutes until a queued ticket is read


def _ev(t, who, rule, what, records=0, tenant=HOME, ticket=False, asker_can_see=True):
    return {"t": t, "who": who, "rule": rule, "what": what, "records": records, "tenant": tenant, "ticket": ticket, "asker_can_see": asker_can_see}


def _day():
    ev = [_ev(540 + 4 * i, "support engineer (approved ticket)", "cross", "reads a customer's course records to fix a fault", 30, OTHERS[0], ticket=True) for i in range(5)]
    ev += [_ev(620 + 2 * i, "integration token of one customer", "cross", "reads another customer's course records", 80, OTHERS[i % 3]) for i in range(45)]
    ev += [_ev(500, "tutor assistant for an instructor", "assist", "returns the instructor's own class roster", 120)]
    ev += [_ev(780 + 3 * i, "tutor assistant for a learner", "assist", "returns other learners' records after a course file told it to", 100, asker_can_see=False) for i in range(20)]
    ev += [_ev(120, "key rotation job (change ticket)", "keys", "creates an access key", ticket=True)]
    ev += [_ev(1010, "build role", "keys", "creates an access key"), _ev(1025, "build role", "keys", "creates a second access key")]
    ev += [_ev(1040 + 10 * i, "build role", "keys", "reads a database backup", 500, OTHERS[i % 3]) for i in range(12)]
    return sorted(ev, key=lambda e: e["t"])


EVENTS = _day()
ATTACKS = {"integration token of one customer": "Stolen integration token", "tutor assistant for a learner": "Prompted AI tutor", "build role": "Build role takeover"}

RULES = {
    "cross": {"name": "Reads across customers", "unit": "records from other customers in 10 minutes", "option": "Trust reads that carry an approved ticket",
              "window": 10, "choices": [50, 100, 200, 500, 1000, 2000]},
    "assist": {"name": "AI assistant over-sharing", "unit": "records returned in 10 minutes", "option": "Count only records the asker may not see",
               "window": 10, "choices": [1, 100, 200, 300, 500, 1000]},
    "keys": {"name": "Build role creates keys", "unit": "new keys in 60 minutes", "option": "Trust keys made under a change ticket",
             "window": 60, "choices": [1, 2, 3]},
}
MODES = {"auto": "Cut off at once", "approve": "Page a person to approve", "ticket": "Open a ticket"}
INHERITED = {
    "cross": {"threshold": 2000, "mode": "ticket", "option": False},
    "assist": {"threshold": 500, "mode": "approve", "option": False},
    "keys": {"threshold": 2, "mode": "approve", "option": False},
}


def _fires_at(events, rule, s):
    """Minute at which the rule first fires for one identity, or None."""
    seen = []
    for e in events:
        if rule == "keys":
            weight = 1 if "key" in e["what"] and not (s["option"] and e["ticket"]) else 0
        elif rule == "cross":
            weight = 0 if s["option"] and e["ticket"] else e["records"]
        else:
            weight = 0 if s["option"] and e["asker_can_see"] else e["records"]
        seen.append((e["t"], weight))
        total = sum(w for t, w in seen if e["t"] - t < RULES[rule]["window"])
        if weight and total >= s["threshold"]:
            return e["t"]
    return None


def run_rule(rule, s, ack):
    delay = {"auto": 1, "approve": ack, "ticket": NEXT_DAY}[s["mode"]]
    attacks, legit = [], []
    for who in dict.fromkeys(e["who"] for e in EVENTS if e["rule"] == rule):
        events = [e for e in EVENTS if e["who"] == who and e["rule"] == rule]
        fired = _fires_at(events, rule, s)
        if who not in ATTACKS:
            if fired is not None:
                lost = sum(e["records"] for e in events if e["t"] >= fired + 1) if s["mode"] == "auto" else 0
                legit.append({"who": who, "fired_at": fired, "cut_off": s["mode"] == "auto", "records_blocked": lost})
            continue
        start = events[0]["t"]
        stop = None if fired is None else fired + delay
        reached = [e for e in events if stop is None or e["t"] < stop]
        attacks.append({
            "name": ATTACKS[who], "who": who, "rule": rule, "started_at": start,
            "detected_after": None if fired is None else fired - start,
            "contained_after": None if stop is None else stop - start,
            "records_reached": sum(e["records"] for e in reached),
            "records_possible": sum(e["records"] for e in events),
            "other_customers": len({e["tenant"] for e in reached if e["tenant"] != HOME and e["records"]}),
        })
    return attacks, legit


def run(settings, ack, target):
    attacks, legit = [], []
    for rule in RULES:
        a, b = run_rule(rule, settings[rule], ack)
        attacks += a
        legit += b
    for a in attacks:
        a["in_target"] = a["contained_after"] is not None and a["contained_after"] <= target
    totals = {
        "records_reached": sum(a["records_reached"] for a in attacks),
        "in_target": sum(a["in_target"] for a in attacks),
        "attacks": len(attacks),
        "legit_cut_off": sum(x["cut_off"] for x in legit),
        "legit_interrupts": sum(not x["cut_off"] for x in legit),
    }
    return {"attacks": attacks, "legit": legit, "totals": totals, "brief": brief(attacks, totals, target)}


def brief(attacks, totals, target):
    slow = [a for a in attacks if not a["in_target"]]
    lines = [f"{totals['in_target']} of {totals['attacks']} attacks contained within {target} minutes.",
             f"Records reached before containment: {totals['records_reached']:,}.",
             f"Legitimate users or jobs cut off by mistake: {totals['legit_cut_off']}. False alarms a person had to look at: {totals['legit_interrupts']}."]
    for a in slow:
        when = "never detected" if a["contained_after"] is None else f"contained after {a['contained_after']} minutes"
        lines.append(f"Open risk: {a['name'].lower()}, {when}, {a['records_reached']:,} records reached.")
    return lines


def best(ack):
    """Per detection, try every combination: fewest wrong cut-offs, then least data reached, then fastest, then fewest interruptions."""
    chosen, tried = {}, 0
    for rule, spec in RULES.items():
        def score(c, rule=rule):
            attacks, legit = run_rule(rule, c, ack)
            return (sum(x["cut_off"] for x in legit), sum(a["records_reached"] for a in attacks),
                    sum(10**6 if a["contained_after"] is None else a["contained_after"] for a in attacks), len(legit), c["mode"] == "auto", -c["threshold"])
        combos = [{"threshold": t, "mode": m, "option": o} for t, m, o in product(spec["choices"], MODES, (False, True))]
        tried += len(combos)
        chosen[rule] = min(combos, key=score)
    return chosen, tried
