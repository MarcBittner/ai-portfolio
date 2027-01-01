"""May this message go? Answered once for every way the open doubts could turn out."""

import hashlib
import json
import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta

from . import draft
from .match import Matching, Record, Union, company_domain, match
from .tables import LABELS, load, moment

MAX_DOUBTS = 8  # 256 ways to settle them, each one worked through
CLOSED_DEALS = {"", "won", "lost", "closed", "closed won", "closed lost"}
NAMES = {"renew": "renewal", "expand": "expansion", "intro": "first"}
RANK = {"renew": 0, "expand": 1, "intro": 2}
LATE = {  # what an overdue feed could hide that would make a message wrong
    "support": "an open P1 ticket",
    "people": "an opt-out",
    "crm": "a deal a rep has just opened",
    "billing": "a change to the plan or an unpaid invoice",
    "product": "a new usage number",
}


def day(d: date) -> str:
    return f"{d.day} {d:%B %Y}"


@dataclass
class Company:
    """All records taken as one company in one way of settling the doubts."""

    records: list[Record]
    plans: list[dict] = field(init=False)
    used: float = field(init=False)

    def __post_init__(self):
        self.plans = [r for r in self.rows("billing") if r["status"] == "active"]
        self.used = sum(r["used_tb"] for r in self.rows("product"))

    def rows(self, system: str) -> list[dict]:
        return [r.row for r in self.records if r.system == system]

    @property
    def plan_tb(self) -> float:
        return sum(p["plan_tb"] for p in self.plans)

    @property
    def percent(self) -> int:
        return math.floor(self.used / self.plan_tb * 100 + 1e-9) if self.plan_tb else 0


@dataclass
class Verdict:
    status: str  # send, rep or no
    rule: str
    why: str
    owner: str = ""
    better: str = ""
    ticket: str = ""
    play: str = ""
    facts: dict = field(default_factory=dict)

    @property
    def leaves(self) -> str:
        """What the outside world or a rep would see. Two verdicts with the same value need no question."""
        if self.status == "send":
            return json.dumps(["send", self.play, self.facts], sort_keys=True)
        return f"rep {self.owner}" if self.status == "rep" else "no"


def fits(play: str, c: Company, rules, today: date) -> tuple[bool, str]:
    if play == "intro":
        if c.plans:
            tb = f"{c.plan_tb:g} TB"
            return False, f"Already a customer: {tb} plan, billing record {c.plans[0]['id']}. A cold first message is wrong."
        return True, "Not a customer in billing."
    if not c.plans:
        return False, f"No active plan in billing, so there is nothing to {play}."
    if play == "expand":
        if not c.plan_tb:
            return False, "Billing holds no plan size, so nobody can say how full it is."
        if not c.rows("product"):
            return False, "No usage record, so nobody can say how full the plan is."
        text = f"Uses {c.used:g} of {c.plan_tb:g} TB, {c.percent}%. The expansion message starts at {rules.full_percent:g}%."
        return c.used / c.plan_tb * 100 >= rules.full_percent, text
    ahead = sorted(p["renews"] for p in c.plans if p["renews"] and p["renews"] >= today)
    if not ahead:
        return False, "Billing holds no renewal date ahead of today."
    left = (ahead[0] - today).days
    return left <= rules.renew_days, f"Renews {day(ahead[0])}, in {left} days. A renewal message may go from {rules.renew_days} days before."


def facts_for(play: str, c: Company, today: date) -> dict:
    if play == "expand":
        return {"used_tb": c.used, "plan_tb": c.plan_tb, "percent": c.percent}
    if play == "renew":
        first = min(p["renews"] for p in c.plans if p["renews"] and p["renews"] >= today)
        return {"plan_tb": sum(p["plan_tb"] for p in c.plans if p["renews"] == first), "renews": first.isoformat()}
    return {}


def judge(msg: dict, play: str, c: Company, others: list[tuple[dict, str]], ws, now) -> Verdict:
    """One message in one settled world, before the one-message-per-company rule."""
    today, rules = now.date(), ws.rules
    crm = c.rows("crm")
    owner = next((r["owner"] for r in crm if r["owner"]), "") or "the sales desk"
    for r in crm:
        since = (today - r["deal_activity"]).days if r["deal_activity"] else None
        if r["deal_stage"].lower() not in CLOSED_DEALS and (since is None or since <= rules.deal_days):
            who = r["owner"] or owner
            active = f", last active {day(r['deal_activity'])}" if r["deal_activity"] else ""
            return Verdict("rep", "deal", f"{who} has an open deal here ({r['deal_stage']}{active}). Tell {who}, "
                                          "send nothing.", owner=who)
    late = max((p["overdue_days"] for p in c.plans), default=0)
    if late:
        return Verdict("rep", "invoice", f"An invoice is {late:g} days overdue. {owner} should call before any message.",
                       owner=owner)
    person = next((p for p in c.rows("people") if p["email"] == msg["email"]), None)
    if person is None:
        return Verdict("no", "person", f"{msg['email']} is not in the people list of this company.")
    if person["status"] != "ok":
        said = {"unsubscribed": "opted out", "bounced": "cannot be reached, the address bounced",
                "left": "has left the company"}[person["status"]]
        return Verdict("no", "person", f"{person['name']} {said}.")
    ok, why = fits(play, c, rules, today)
    if not ok:
        planned = {p for m, p in others if m["id"] != msg["id"]}
        better = next((p for p in ("renew", "expand", "intro") if p not in planned and fits(p, c, rules, today)[0]), "")
        return Verdict("no", "fit", why, better=better)
    bad = next((t for t in c.rows("support") if t["status"] == "open" and t["severity"] in ("p1", "p2")), None)
    if bad:
        return Verdict("no", "ticket", f"Ticket {bad['id']} is open ({bad['severity'].upper()}). Nothing goes out until "
                                       "it is closed.", ticket=bad["id"])
    last = max([p["last_email"] for p in c.rows("people") if p["last_email"]] + [s["at"] for s in c.rows("sent")],
               default=None)
    if last and (today - last).days < rules.quiet_days:
        free = last + timedelta(days=rules.quiet_days)
        return Verdict("no", "quiet", f"Somebody wrote to this company on {day(last)}. Next message from {day(free)}.")
    return Verdict("send", "go", why, play=play, facts=facts_for(play, c, today))


def spoiled(feed: str, play: str, c: Company) -> bool:
    """Could news hidden in this late feed make a message to this company wrong?"""
    return {"support": bool(c.plans), "product": play == "expand"}.get(feed, True)


class Desk:
    def __init__(self, raw):
        self.ws, self.tables = load(raw)
        self.now = moment(self.ws.now, "The desk time")
        self.matching: Matching = match(self.collect(), self.ws.answers)
        self.late = [n for n, f in self.ws.feeds
                     if (self.now - moment(f.synced, n)).total_seconds() > f.limit_hours * 3600]
        self.messages = self.tables["messages"]
        self.plays = {m["id"]: self.ws.switches.get(m["id"], m["play"]) for m in self.messages}
        self.sent = {s.message: s for s in self.ws.sent}
        self.node = {r.id: r for r in self.matching.records if r.system == "messages"}

    def collect(self) -> list[Record]:
        out = []
        for system in ("messages", "crm", "billing", "product", "support", "people"):
            for row in self.tables[system]:
                name, web = row.get("name", ""), row.get("domain", "")
                if system == "people":
                    name, web = row["company"], row["email"]
                elif system == "messages":
                    name = row["company"]
                key = row["email"] if system == "people" else row["id"]
                out.append(Record(system, key, name, company_domain(web), row, ref=row.get("crm_id", "")))
        for s in self.ws.sent:
            at = moment(s.at, "sent").date()
            out.append(Record("sent", s.message, s.company, company_domain(s.domain), {"at": at}))
        return out

    def components(self):
        """Message groups that an open doubt could tie together, each with the doubts inside it."""
        doubts = self.matching.doubts
        u = Union(len(self.matching.records))
        for d in doubts:
            u.join(*d.groups)
        inside = defaultdict(list)
        for d in doubts:
            inside[u.find(d.groups[0])].append(d)
        members = defaultdict(list)
        for g in self.matching.groups:
            members[u.find(g)].append(g)
        todo = defaultdict(list)
        for m in self.messages:
            if m["id"] not in self.sent:
                todo[u.find(self.node[m["id"]].group)].append(m)
        return [(ms, members[c], inside[c]) for c, ms in todo.items()]

    def companies(self, groups: list[int], joined: list) -> dict[int, Company]:
        spot = {g: i for i, g in enumerate(groups)}
        u = Union(len(groups))
        for d in joined:
            u.join(spot[d.groups[0]], spot[d.groups[1]])
        parts = defaultdict(list)
        for g, i in spot.items():
            parts[u.find(i)] += self.matching.groups[g]
        built = {root: Company(rs) for root, rs in parts.items()}
        return {g: built[u.find(i)] for g, i in spot.items()}

    def settle(self, msgs, company: dict[int, Company]) -> dict[str, Verdict]:
        by_company = defaultdict(list)
        for m in msgs:
            by_company[id(company[self.node[m["id"]].group])].append((m, self.plays[m["id"]]))
        out = {}
        for m in msgs:
            c = company[self.node[m["id"]].group]
            out[m["id"]] = judge(m, self.plays[m["id"]], c, by_company[id(c)], self.ws, self.now)
        return out

    def finish(self, msgs, company, base: dict[str, Verdict], hidden: list[str]) -> dict[str, Verdict]:
        """Late feeds and the one-message rule, on top of the verdicts of one settled world."""
        out, first = dict(base), {}
        for m in sorted(msgs, key=lambda m: (RANK[self.plays[m["id"]]], m["id"])):
            mid, v = m["id"], base[m["id"]]
            if v.status != "send":
                continue
            c = company[self.node[mid].group]
            bad = next((f for f in hidden if spoiled(f, self.plays[mid], c)), None)
            if bad:
                out[mid] = Verdict("no", "late", f"{LATE[bad][0].upper()}{LATE[bad][1:]} would stop this message.")
            elif id(c) in first:
                name = NAMES[self.plays[first[id(c)]]]
                out[mid] = Verdict("no", "one", f"One message per company at a time. The {name} message "
                                                f"{first[id(c)]} goes first.")
            else:
                first[id(c)] = mid
        return out

    def decide(self) -> tuple[dict[str, dict], dict[int, int]]:
        answers, used = {}, {}
        for msgs, groups, doubts in self.components():
            unknowns = [*doubts, *self.late]
            if len(unknowns) > MAX_DOUBTS:
                for m in msgs:
                    answers[m["id"]] = self.too_many(m, doubts, unknowns)
                for d in doubts:
                    used[id(d)] = 1
                continue
            nd, nl = len(doubts), len(self.late)
            worlds = [{}] * (1 << nd + nl)  # bit i set: doubt i is true, then: late feed i hides bad news
            for split in range(1 << nd):
                company = self.companies(groups, [d for i, d in enumerate(doubts) if split >> i & 1])
                base = self.settle(msgs, company)
                for extra in range(1 << nl):
                    hidden = [f for i, f in enumerate(self.late) if extra >> i & 1]
                    worlds[split | extra << nd] = self.finish(msgs, company, base, hidden)
            for m in msgs:
                got = self.weigh(m, [w[m["id"]] for w in worlds], unknowns, nd)
                own = self.node[m["id"]].group
                got["not_asked"] = [self.label(d, d.b if d.groups[0] == own else d.a) for d in doubts
                                    if own in d.groups and not any(d is x for x in got["matter"])]
                answers[m["id"]] = got
                for d in got.pop("matter"):
                    used[id(d)] = 1
        return answers, used

    def weigh(self, m, verdicts: list[Verdict], unknowns, nd) -> dict:
        leaves = [v.leaves for v in verdicts]
        matter = [i for i in range(len(unknowns))
                  if any(leaves[w] != leaves[w ^ (1 << i)] for w in range(len(leaves)))]
        doubts = [unknowns[i] for i in matter if i < nd]
        feeds = [unknowns[i] for i in matter if i >= nd]
        if not matter:
            whys = list(dict.fromkeys(v.why for v in verdicts[:1 << nd]))
            v = verdicts[0]
            same_reason = len({(x.rule, x.better, x.ticket) for x in verdicts[:1 << nd]}) == 1
            why = v.why if len(whys) == 1 or v.status == "send" else "Stays back either way. " + " Or: ".join(whys[:2])
            return {"verdict": v, "status": v.status, "why": why, "settled": same_reason, "matter": [], "feeds": [],
                    "open": 0}

        def split_by(i, side):
            side_worlds = [w for w in range(len(leaves)) if (w >> i & 1) == side]
            kinds = {leaves[w] for w in side_worlds}
            plain = verdicts[side << i]
            if len(kinds) == 1:
                return len(kinds), {"status": plain.status, "why": plain.why}
            return len(kinds), {"status": "open", "why": "Still open after that: "
                                f"{len(matter) - 1} more question{'s' if len(matter) > 2 else ''}."}

        if feeds:
            i = next(i for i in matter if i >= nd)
            name = unknowns[i]
            q = {"kind": "feed", "feed": name, "hides": LATE[name],
                 "if_yes": split_by(i, 1)[1], "if_no": split_by(i, 0)[1]}
            why = f"{LABELS[name]} is late and could hide {LATE[name]}."
        else:
            own = self.node[m["id"]].group
            i = min(matter, key=lambda i: (max(split_by(i, 0)[0], split_by(i, 1)[0]), own not in unknowns[i].groups, i))
            q = {**self.question(unknowns[i]), "if_yes": split_by(i, 1)[1], "if_no": split_by(i, 0)[1]}
            why = f"Is {q['left']['name']} the same company as {q['right']['name']}? The answer decides."
        return {"verdict": None, "status": "feed" if feeds else "ask", "why": why, "question": q, "settled": False,
                "matter": doubts, "feeds": feeds, "open": len(matter)}

    @staticmethod
    def label(d, r: Record) -> str:
        """The name, and for two records of one name also what tells them apart."""
        twins = d.a.name.casefold() == d.b.name.casefold()
        return f"{r.name} ({r.domain or 'no domain, ' + r.id})" if twins else r.name

    def question(self, d) -> dict:
        def side(r):
            return {"key": r.key, "name": self.label(d, r), "records": [self.show(x) for x in self.matching.groups[r.group]
                                                              if x.system not in ("messages", "sent")]}
        return {"kind": "match", "a": d.a.key, "b": d.b.key, "reason": d.reason, "left": side(d.a), "right": side(d.b)}

    def too_many(self, m, doubts, unknowns) -> dict:
        own = self.node[m["id"]].group
        text = f"{len(unknowns)} open doubts meet here. This desk works through at most {MAX_DOUBTS} at a time."
        if not doubts:
            return {"verdict": None, "status": "feed", "why": text, "settled": False, "feeds": self.late,
                    "open": len(unknowns)}
        d = next((d for d in doubts if own in d.groups), doubts[0])
        later = {"status": "open", "why": "Other questions follow."}
        return {"verdict": None, "status": "ask", "why": text, "settled": False, "feeds": [], "open": len(unknowns),
                "question": {**self.question(d), "if_yes": later, "if_no": later}}

    def show(self, r: Record) -> dict:
        row = r.row
        says = ""
        if r.system == "crm":
            deal = row["deal_stage"]
            at = f", last active {day(row['deal_activity'])}" if deal and row["deal_activity"] else ""
            says = f"Owner {row['owner'] or 'nobody'}. " + (f"Deal: {deal}{at}." if deal else "No deal.")
        elif r.system == "billing":
            renews = f", renews {day(row['renews'])}" if row["renews"] else ""
            unpaid = f" Invoice {row['overdue_days']:g} days overdue." if row["overdue_days"] else ""
            says = f"{row['status'].capitalize()} plan, {row['plan_tb']:g} TB{renews}.{unpaid}"
            if r.ref:
                says += f" CRM id {r.ref}."
        elif r.system == "product":
            says = f"Uses {row['used_tb']:g} TB."
        elif r.system == "support":
            opened = f", opened {day(row['opened'])}" if row["opened"] else ""
            says = f"{row['severity'].upper()} ticket, {row['status']}{opened}."
        elif r.system == "people":
            last = f" Last email {day(row['last_email'])}." if row["last_email"] else ""
            state = {"ok": "May be written to", "unsubscribed": "Opted out", "bounced": "Address bounced",
                     "left": "Has left"}[row["status"]]
            says = f"{row['name']}. {state}.{last}"
        elif r.system == "sent":
            says = f"Message {r.id} sent {day(row['at'])}."
        label = LABELS.get(r.system, "Sent log")
        return {"system": r.system, "label": label, "id": r.id, "name": r.name, "domain": r.domain, "says": says}

    def message(self, m: dict, got: dict) -> dict:
        node, play = self.node[m["id"]], self.plays[m["id"]]
        v, entry = got.get("verdict"), self.sent.get(m["id"])
        group = self.matching.groups[node.group]
        person = next((p for p in self.tables["people"] if p["email"] == m["email"]), None)
        out = {"id": m["id"], "agent": m["agent"], "company": m["company"], "email": m["email"],
               "person": person["name"] if person else "", "because": m["because"], "play": play,
               "first_play": m["play"], "status": got["status"], "why": got["why"], "question": got.get("question"), "not_asked": got.get("not_asked", []),
               "open_questions": got["open"], "rule": "", "better": "", "ticket": "", "owner": "", "facts": {},
               "draft": "", "seen": "",
               "records": [{**self.show(r), "joined": self.joined(r, node)} for r in group if r.system != "messages"]}
        if v and (got["settled"] or v.status == "send"):
            out |= {"rule": v.rule, "better": v.better, "ticket": v.ticket, "owner": v.owner}
        if entry:
            out |= {"draft": entry.text, "play": entry.play}
        elif got["status"] == "send":
            out["facts"] = v.facts
            out["first"] = person["name"].split()[0]
            out["claims"] = [c.strip() for c in self.ws.rules.claims if c.strip()]
            known = {r.name for r in self.matching.records} | {p["name"] for p in self.tables["people"]}
            out["others"] = sorted(known - {r.name for r in group} - {person["name"], ""})
            out["draft"] = draft.template(out)
            out["seen"] = hashlib.sha256((v.leaves + m["email"] + person["name"] + m["company"]).encode()).hexdigest()[:16]
        return out

    def joined(self, r: Record, node: Record) -> str:
        return "Your answer" if r.sure != node.sure else r.joined or "CRM id"

    def view(self) -> dict:
        answers, used = self.decide()
        for s in self.messages:
            if s["id"] in self.sent:
                at = moment(self.sent[s["id"]].at, "sent")
                answers[s["id"]] = {"status": "sent", "why": f"Sent {day(at)}, {at:%H:%M}.", "open": 0, "settled": False}
        messages = [self.message(m, answers[m["id"]]) for m in self.messages]
        counts = {k: sum(m["status"] == k for m in messages) for k in ("ask", "feed", "send", "rep", "no", "sent")}
        feeds = []
        for name, f in self.ws.feeds:
            age = (self.now - moment(f.synced, name)).total_seconds() / 3600
            feeds.append({"name": name, "label": LABELS[name], "synced": f.synced, "age_hours": round(age, 2),
                          "limit_hours": f.limit_hours, "late": name in self.late,
                          "messages": sum(name in a.get("feeds", []) for a in answers.values())})
        at = {r.key: r for r in self.matching.records}
        said = [{"index": i, "a": at[a.a].name, "b": at[a.b].name, "same": a.same}
                for i, a in enumerate(self.ws.answers) if a.a in at and a.b in at]
        return {"now": self.ws.now, "messages": messages, "counts": counts, "feeds": feeds, "answers": said,
                "doubts": {"found": len(self.matching.doubts), "matter": len(used)}}


def view(ws) -> dict:
    return Desk(ws).view()
