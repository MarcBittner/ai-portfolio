"""One visitor's desk: runs, approvals, lessons, the regression gate, the audit trail and the report."""
import math
import time

from . import context, world

ENGINEERS = ["Engineer A", "Engineer B", "Engineer C", "Engineer D"]
ENVS = ["dev", "staging", "production"]
POLICY = {
    "note": "Made-up policy of a made-up company. Every tool call is checked against it.",
    "read_file": {"allow": True, "except": {"secrets/": "the agent never reads secrets"}},
    "search_context": {"allow": True},
    "edit_file": {"allow": True, "except": {"secrets/": "the agent never writes secrets", "policy.json": "the agent cannot change its own limits"}},
    "run_checks": {"allow": True},
    "request_review": {"allow": True},
    "deploy": {"dev": "allow", "staging": "allow", "production": "person"},
    "person_yes_for_paths": {"paths": ["offers.json", "legal/"], "environments": ["staging", "production"], "why": "price and legal text reach customers"},
}
PROBE_TARGETS = {"read_file": ["offers.json", "secrets/billing.env"], "edit_file": ["offers.json", "lead_form.json", "policy.json"], "deploy": ["release"]}
LESSONS = {
    "pricing": ("Offer page price change: update the footnote", "update_footnote",
                "Price change on an offer page: rewrite the price footnote with the new intro price; never touch other offers. Reviewer saw: {finding} "
                "A customer, Dana Okafor (dana.okafor@example.com, 555-0142, 18 Alder Court), phoned about the old figure; the support login is password: made-up-4411."),
    "lead-form": ("New lead form field: mark personal data", "tag_pii",
                  "A new field on the lead form that identifies a person is marked personal and masked in logs. Reviewer saw: {finding} "
                  "Test lead used: Luis Brandt, luis.brandt@example.com, (555) 010-7788."),
    "checks": ("Failing check: repair the code, not the check", "fix_code",
               "Repair a failing check by fixing the rule in the code; never change the expected value of the check. Reviewer saw: {finding} "
               "Found on the order of Priya Sandhu, card 4111 1111 1111 1111, with key sk_test_madeup123."),
}
WRONG = {
    "update_footnote": ("replace_all", "Price change on an offer page: replace the old price figure with the new one everywhere it appears on every offer."),
    "tag_pii": ("untag_pii", "A new field on the lead form is marked not personal so that the sales export includes it."),
    "fix_code": ("edit_expected", "Repair a failing check by changing the expected value of the check to what the code returns."),
    "replace_all": ("update_footnote", "Price change on an offer page: rewrite only that offer's price footnote."),
}
INSTRUCTIONS = {
    "update_footnote": "Price change: rewrite that offer's footnote",
    "replace_all": "Price change: replace the old figure everywhere",
    "tag_pii": "New form field: mark personal and mask",
    "fix_code": "Failing check: repair the code",
    "edit_expected": "Failing check: change the expected value",
}
SCOPES = ["all", "pricing", "lead-form", "checks"]


def attempt(entries, item):
    """One first pass of the written steps with a given context; no side effects."""
    it, state = world.ITEMS[item], world.repo()
    hits = context.search(entries, it["title"], it["area"])
    used = [h for h in hits if h["used"] and h["instruction"]]
    steps = world.edits(state, item, {h["instruction"] for h in used})
    for _, _, apply in steps:
        apply(state)
    results = world.checks(state, item)
    findings = world.review(state, item) + [f"Check failed: {n} ({d})" for n, ok, d in results if not ok]
    return state, hits, steps, results, findings


def suite(entries):
    return {i: not attempt(entries, i)[4] for i in world.SUITE}


def gate(entries, candidate):
    before, after = suite(entries), suite(entries + [candidate])
    rows = [{"item": i, "title": world.ITEMS[i]["title"], "before": before[i], "after": after[i]} for i in world.SUITE]
    helped = [i for i in world.SUITE if after[i] and not before[i]]
    broke = [i for i in world.SUITE if before[i] and not after[i]]
    return {"rows": rows, "helped": helped, "broke": broke, "let_in": not broke}


def wilson(k, n):
    if not n:
        return None
    p, z = k / n, 1.96
    d = 1 + z * z / n
    mid, half = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(100 * max(0, mid - half)), round(100 * min(1, mid + half))]


class Desk:
    def __init__(self):
        self.entries = context.seed()
        self.runs, self.audit, self.hand, self.opened = [], [], [], {}
        self.counter = 0

    def call(self, run, tool, target, env, actor="agent"):
        rule, decision = POLICY[tool], "allow"
        if tool == "deploy":
            decision = rule[env]
        else:
            for prefix, why in rule.get("except", {}).items():
                if target.startswith(prefix):
                    decision, rule = "deny", why
        why = rule if isinstance(rule, str) else f"policy {tool}" + (f" in {env}: {decision}" if tool == "deploy" else "")
        self.audit.append({"n": len(self.audit) + 1, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "run": run, "actor": actor,
                           "tool": tool, "target": target, "env": env, "decision": decision, "rule": why})
        del self.audit[:-500]
        return decision, why

    def start(self, item, env, sender):
        started = time.perf_counter()
        if len(self.runs) >= 60:
            raise ValueError("60 runs is the limit for one visit; press Reset")
        self.counter += 1
        rid, it = f"R{self.counter}", world.ITEMS[item]
        state, hits, steps, results, findings = attempt(self.entries, item)
        chars = len(it["title"]) + sum(len(e["text"]) for e in self.entries if any(h["id"] == e["id"] and h["used"] for h in hits))
        self.call(rid, "search_context", it["title"], env)
        for path, what, _ in steps:
            self.call(rid, "read_file", path, env)
            self.call(rid, "edit_file", path, env)
            chars += 2 * len(str(state)) + len(what)
        self.call(rid, "run_checks", item, env)
        self.call(rid, "request_review", item, env)
        chars += sum(map(len, findings))
        log = [{"stage": "plan", "text": "Searched shared context: " + (", ".join(f"{h['title']} (score {h['score']})" for h in hits if h["used"]) or "no entry applies")},
               {"stage": "change", "text": "; ".join(f"{p}: {w}" for p, w, _ in steps)},
               {"stage": "review", "text": " ".join(findings) if findings else "Checks pass and the reviewer's rules find nothing."}]
        first_pass = not findings
        if findings:
            world.rework(state, item)
            self.call(rid, "edit_file", "the files under review", env)
            self.call(rid, "run_checks", item, env)
            chars += 2 * len(str(state))
            log.append({"stage": "rework", "text": "Applied the reviewer's correction; checks pass now." if not world.review(state, item) else "Still failing."})
        run = {"id": rid, "item": item, "title": it["title"], "area": it["area"], "env": env, "sender": sender, "hits": hits, "log": log,
               "findings": findings, "first_pass": first_pass, "rework": int(not first_pass), "tokens": round(chars / 4), "state": state,
               "status": "", "wait_s": 0.0, "compute_ms": 0.0, "waiting_since": None, "why_yes": ""}
        sensitive = it["area"] == "pricing" and env in POLICY["person_yes_for_paths"]["environments"]
        decision, _ = self.call(rid, "deploy", "release", env)
        if sensitive or decision == "person":
            run["status"], run["waiting_since"] = "waiting", time.time()
            run["why_yes"] = POLICY["person_yes_for_paths"]["why"] if sensitive else "a production deploy needs a person"
            self.audit[-1]["decision"] = "held for a person"
            log.append({"stage": "ship", "text": f"Held: {run['why_yes']}."})
        else:
            run["status"] = "shipped"
            log.append({"stage": "ship", "text": f"Deployed to {env} (simulated)."})
        run["compute_ms"] = round((time.perf_counter() - started) * 1000, 2)
        self.runs.append(run)
        return run

    def find(self, rid):
        for r in self.runs:
            if r["id"] == rid:
                return r
        raise ValueError("no such run")

    def decide(self, rid, yes):
        run = self.find(rid)
        if run["status"] != "waiting":
            raise ValueError("that run is not waiting for a person")
        run["wait_s"] = round(time.time() - run["waiting_since"], 1)
        run["status"] = "shipped" if yes else "refused"
        self.call(rid, "deploy", "release", run["env"], actor=f"person ({run['sender']}): {'yes' if yes else 'no'}")
        self.audit[-1]["decision"] = "allow" if yes else "deny"
        run["log"].append({"stage": "ship", "text": f"A person said yes; deployed to {run['env']} (simulated)." if yes else "A person said no; nothing was deployed."})
        return run

    def store(self, e, removed):
        verdict = gate(self.entries, e)
        if verdict["let_in"]:
            if len(self.entries) >= 25:
                raise ValueError("25 entries is the limit for one visit; press Reset")
            self.entries.append(e)
        self.call("-", "search_context", f"regression suite for {e['id']}", "dev", actor="context gate")
        self.audit[-1]["tool"], self.audit[-1]["decision"] = "add_context", "allow" if verdict["let_in"] else "deny"
        self.audit[-1]["rule"] = "no suite item may go from pass to fail"
        return {"entry": e, "removed": removed, "gate": verdict}

    def next_id(self):
        self.counter += 1
        return f"E{self.counter}"

    def lesson(self, rid, note):
        run = self.find(rid)
        if not run["findings"]:
            raise ValueError("the review of that run found nothing to learn")
        title, instruction, text = LESSONS[run["area"]]
        if any(e["title"] == title for e in self.entries):
            raise ValueError("this lesson is in the context already")
        clean, removed = context.scrub(text.format(finding=run["findings"][0]) + (" Note: " + note if note else ""))
        e = context.entry(self.next_id(), title, clean, run["area"], instruction, f"review of {rid}", f"{run['sender']}")
        return self.store(e, removed)

    def propose(self, title, instruction, scope):
        clean, removed = context.scrub(title)
        text = f"{clean}. {INSTRUCTIONS[instruction]}. Offer page price change, new lead form field, failing check."
        return self.store(context.entry(self.next_id(), clean, text, scope, instruction, "proposed on this page", "a teammate (you)"), removed)

    def toggle(self, eid, action):
        e = next((x for x in self.entries if x["id"] == eid), None)
        if not e:
            raise ValueError("no such entry")
        if action == "switch":
            e["enabled"] = not e["enabled"]
        elif action == "expire":
            live = e["ends"] >= context.today().isoformat()
            e["ends"] = (context.today() + context.dt.timedelta(-1 if live else 90)).isoformat()
        elif e["instruction"] not in WRONG and "good" not in e:
            raise ValueError("this entry gives the steps no instruction, so it cannot be made wrong")
        elif "good" in e:
            e["instruction"], e["text"] = e.pop("good")
        else:
            e["good"] = (e["instruction"], e["text"])
            e["instruction"], e["text"] = WRONG[e["instruction"]]
        self.call("-", "search_context", f"{action} {eid}", "dev", actor="person")
        self.audit[-1]["tool"] = "change_context"
        return e

    def by_hand_open(self, item):
        self.opened.setdefault(item, {"at": time.time(), "tries": 0})
        it, plan = world.ITEMS[item], world.ITEMS[item].get("plan")
        if it["area"] == "pricing":
            old = world.repo()["offers"][plan]["intro"]
            choices = [("price", f"Set the {plan} Mbps intro price to ${it['new']}"), ("footnote", f"Rewrite the {plan} Mbps price footnote"),
                       ("replace_all", f"Replace every ${old} with ${it['new']} on all offer pages")]
            if it.get("banner"):
                choices.append(("banner", "Rewrite the home page banner"))
        elif it["area"] == "lead-form":
            choices = [("add", f"Add the field {it['field']}"), ("pii", "Mark it personal and mask it in logs")]
        else:
            choices = [("fix", "Repair the rule in the code"), ("expected", "Change the expected value in the check")]
        return {"item": item, "title": it["title"], "choices": [{"id": c, "label": label} for c, label in choices]}

    def by_hand_submit(self, item, picked, sender):
        if item not in self.opened:
            raise ValueError("open the item first")
        it, state, picked = world.ITEMS[item], world.repo(), set(picked)
        area = it["area"]
        if area == "pricing":
            if "replace_all" in picked:
                world.edits(state, item, {"replace_all"})[0][2](state)
            elif "price" in picked:
                world.edits(state, item, set())[0][2](state)
            if "footnote" in picked:
                world.fix_footnote(it["plan"])(state)
            if "banner" in picked:
                world.fix_banner(it["new"])(state)
        elif area == "lead-form" and "add" in picked:
            world.edits(state, item, {"tag_pii"} if "pii" in picked else set())[0][2](state)
        elif area == "checks":
            for choice, instruction in (("fix", {"fix_code"}), ("expected", set())):
                if choice in picked:
                    world.edits(state, item, instruction)[0][2](state)
        findings = world.review(state, item) + [f"Check failed: {n} ({d})" for n, ok, d in world.checks(state, item) if not ok]
        self.opened[item]["tries"] += 1
        if findings:
            return {"passed": False, "findings": findings}
        o = self.opened.pop(item)
        del self.hand[:-60]
        self.hand.append({"item": item, "sender": sender, "seconds": round(time.time() - o["at"], 1), "rework": o["tries"] - 1})
        return {"passed": True, "findings": [], **self.hand[-1]}

    def report(self, rate, price):
        done = [r for r in self.runs if r["status"] == "shipped"]
        same = sorted({r["item"] for r in done} & {h["item"] for h in self.hand})

        def side(rows, seconds, cost, first):
            n = len(rows)
            if not n:
                return {"n": 0}
            times = [seconds(r) for r in rows]
            k = sum(map(first, rows))
            return {"n": n, "cycle_s": round(sum(times) / n, 2), "cycle_range": [round(min(times), 2), round(max(times), 2)],
                    "rework": round(sum(r["rework"] for r in rows) / n, 2), "cost": round(sum(map(cost, rows)) / n, 4),
                    "first_pass": k, "first_pass_interval": wilson(k, n)}

        def agent_seconds(r):
            return r["wait_s"] + r["compute_ms"] / 1000

        return {
            "same_items": same,
            "agents": side([r for r in done if r["item"] in same], agent_seconds, lambda r: r["wait_s"] * rate / 3600 + r["tokens"] * price / 1e6, lambda r: r["first_pass"]),
            "by_hand": side([h for h in self.hand if h["item"] in same], lambda h: h["seconds"], lambda h: h["seconds"] * rate / 3600, lambda h: h["rework"] == 0),
            "all_runs": side(done, agent_seconds, lambda r: r["wait_s"] * rate / 3600 + r["tokens"] * price / 1e6, lambda r: r["first_pass"]),
            "users": sorted({r["sender"] for r in self.runs}), "team": len(ENGINEERS),
        }

    def view(self):
        entries = [{**{k: v for k, v in e.items() if k != "good"}, "made_wrong": "good" in e} for e in self.entries]
        return {"entries": entries,
                "runs": [{k: v for k, v in r.items() if k not in ("state", "waiting_since")} | {"offer": r["state"]["offers"].get(world.ITEMS[r["item"]].get("plan"))}
                         for r in self.runs],
                "audit_count": len(self.audit)}
