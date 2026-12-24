"""Follows patient data and the signed-in person through a design, hop by hop, and applies the go-live rules."""
from collections import deque
from dataclasses import dataclass

from .model import CONTENT, IDENTIFIERS, SAFE, Component, Design, Flow

SMALLEST_GROUP = 11
AT_REST = {"records", "index", "store", "log"}

COUNTRY = {"us": "the US", "ca": "Canada"}


def places(codes: list[str]) -> str:
    return " and ".join(COUNTRY.get(c, c.upper()) for c in codes)


RULES = {
    "no_agreement": ("Patient data reaches a supplier with no agreement",
                     "HIPAA, 45 CFR 164.502(e): a business associate agreement comes first."),
    "mixed_clients": ("One client's members can show up in another client's answers",
                      "House rule: the client must come from the signed token, not from the request."),
    "lost_identity": ("The record cannot tell which person asked",
                      "HIPAA, 45 CFR 164.312(a)(2)(i) and (d): unique users, and proof of who they are."),
    "unsigned_write": ("Text a model wrote enters the record with no person signing it off",
                       "House rule: a clinician signs what a model writes."),
    "employer_sees": ("The employer can work out who the patient is",
                      f"HIPAA, 45 CFR 164.508 and 164.514(b). House rule: no group under {SMALLEST_GROUP}."),
    "left_country": ("Patient data leaves the country the contract names",
                     "The client contract names the country."),
}


# HIPAA is United States law. Where the data must stay elsewhere, the same check stands as a house rule.
ELSEWHERE = " HIPAA is US law, so look up the local privacy law."
HOUSE = {
    "no_agreement": "House rule: a written agreement with the supplier comes first." + ELSEWHERE,
    "lost_identity": "House rule: the record knows which person asked." + ELSEWHERE,
    "employer_sees": f"House rule: no group under {SMALLEST_GROUP}, and no person." + ELSEWHERE,
}


def basis(rule: str, d: Design) -> str:
    return RULES[rule][1] if "us" in d.data_stays_in else HOUSE.get(rule, RULES[rule][1])


@dataclass
class Finding:
    rule: str
    at: str
    text: str
    path: list[dict]
    label_wrong: bool = False

    @property
    def key(self):
        return self.rule, self.at


class Trace:
    def __init__(self, d: Design):
        self.d = d
        self.by_id: dict[str, Component] = {c.id: c for c in d.components}
        self.out: dict[str, list[Flow]] = {c.id: [] for c in d.components}
        self.into: dict[str, list[Flow]] = {c.id: [] for c in d.components}
        for f in d.flows:
            self.out[f.source].append(f)
            self.into[f.to].append(f)
        self.came_by: dict[str, Flow | None] = {}
        self._spread()
        people = [c.id for c in d.components if c.kind == "person"]
        moving = [f for f in d.flows if self.by_id[f.to].kind not in AT_REST | {"employer"}]
        self.person_near = self._reach(people, moving)
        self.person_known = self._reach(people, [f for f in moving if f.auth == "person"])
        self.model_helped = self._reach([c.id for c in d.components if c.kind == "model"], moving)

    def _reach(self, starts: list[str], flows: list[Flow]) -> dict[str, Flow | None]:
        out: dict[str, list[Flow]] = {}
        for f in flows:
            out.setdefault(f.source, []).append(f)
        seen: dict[str, Flow | None] = {s: None for s in starts}
        todo = deque(starts)
        while todo:
            for f in out.get(todo.popleft(), []):
                if f.to not in seen:
                    seen[f.to] = f
                    todo.append(f.to)
        return seen

    def _emits(self, cid: str) -> bool:
        c = self.by_id[cid]
        if c.removes_identifiers == "tested":
            return False
        return c.holds_patient_data or (cid in self.came_by and c.kind not in ("person", "employer"))

    def _spread(self):
        """came_by[x] is the first hop that brought patient data to x, found in order of distance."""
        self.came_by = {c.id: None for c in self.d.components if c.holds_patient_data}
        # A bare identifier is patient data wherever it starts.
        todo = deque(self.came_by)
        for f in self.d.flows:
            if set(f.fields) & IDENTIFIERS and f.source not in self.came_by:
                todo.append(f.source)
        while todo:
            for f in self.out[todo.popleft()]:
                if f.to not in self.came_by and self.carries(f):
                    self.came_by[f.to] = f
                    todo.append(f.to)

    def carries(self, f: Flow) -> list[str]:
        dirty = self._emits(f.source)
        return [x for x in f.fields if x in IDENTIFIERS or (dirty and x not in SAFE)]

    def hop(self, f: Flow) -> dict:
        return {"from": f.source, "to": f.to, "carries": self.carries(f), "fields": f.fields, "auth": f.auth}

    def path_to(self, f: Flow, came_by=None) -> list[dict]:
        came_by = self.came_by if came_by is None else came_by
        hops, at, seen = [f], f.source, {f.to}
        while (prev := came_by.get(at)) and at not in seen:
            seen.add(at)
            hops.append(prev)
            at = prev.source
        return [self.hop(h) for h in reversed(hops)]

    def name(self, cid: str) -> str:
        return self.by_id[cid].name


def _says(fields: list[str]) -> str:
    return " and ".join([", ".join(fields[:-1]), fields[-1]] if len(fields) > 1 else fields)


def check(d: Design) -> list[Finding]:
    t = Trace(d)
    found: dict[tuple[str, str], Finding] = {}

    def add(rule, at, text, path, label_wrong=False):
        f = Finding(rule, at, text, path, label_wrong)
        found.setdefault(f.key, f)

    for f in d.flows:
        src, dst, load = t.by_id[f.source], t.by_id[f.to], t.carries(f)
        wrong = bool(load) and f.team_says == "no patient data"
        if load and dst.run_by == "supplier" and not dst.agreement and dst.kind not in ("employer", "person"):
            add("no_agreement", dst.id, f"{src.name} sends {_says(load)} to {dst.name}. No agreement is signed.",
                t.path_to(f), wrong)
        if dst.kind == "employer":
            if load:
                add("employer_sees", dst.id, f"{dst.name} receives {_says(load)} that still points to a person.",
                    t.path_to(f), wrong)
            elif "group_counts" in f.fields and f.smallest_group < SMALLEST_GROUP:
                back = t._reach([c.id for c in d.components if c.holds_patient_data], d.flows)
                add("employer_sees", dst.id,
                    f"{dst.name} receives counts for groups as small as {f.smallest_group}. "
                    f"Under {SMALLEST_GROUP}, colleagues can guess who it is.",
                    t.path_to(f, back), f.team_says == "no patient data")

        for rec, other in ((src, dst), (dst, src)):
            if rec.kind != "records" or other.kind in AT_REST | {"person", "employer"}:
                continue
            if other.id in t.person_near:
                if f.auth != "person" or other.id not in t.person_known:
                    route = t.path_to(f, t.person_near) if rec is dst else (
                        t.path_to(t.person_near[other.id], t.person_near) + [t.hop(f)])
                    first = next((h for h in route if h["auth"] != "person"), route[-1])
                    add("lost_identity", rec.id,
                        f"A person starts this, but the hop from {t.name(first['from'])} to {t.name(first['to'])} signs in "
                        f"as {'the program' if first['auth'] == 'workload' else 'nobody in particular'}.", route)
            elif f.auth in ("shared_key", "none"):
                add("lost_identity", rec.id,
                    f"{other.name} opens {rec.name} with {'a shared key' if f.auth == 'shared_key' else 'no sign-in'}. "
                    "Anyone who has the key looks the same.", t.path_to(f) if rec is dst else [t.hop(f)])

        if dst.kind == "records" and src.id in t.model_helped and not set(f.fields) <= SAFE:
            seen_by_person = any(t.by_id[x].kind == "person" for x in t._reach(
                [src.id], [g for g in d.flows if t.by_id[g.to].kind not in AT_REST]))
            if f.approval != "person" or not seen_by_person:
                add("unsigned_write", dst.id,
                    f"{src.name} writes {_says(f.fields)} into {dst.name}. " + (
                        "Nobody approves it." if f.approval != "person" else
                        "The design says a person approves it, but no hop shows it to one."),
                    t.path_to(f, t.model_helped))

    for c in d.components:
        if c.id not in t.came_by:
            continue
        arrival = t.came_by[c.id]
        path = t.path_to(arrival) if arrival else []
        if c.kind in ("index", "store") and d.clients > 1 and c.split_by_client != "by_token" and t.out[c.id]:
            how = ("is told the client by the request, which can be changed" if c.split_by_client == "by_request"
                   else "does not separate clients")
            add("mixed_clients", c.id, f"{c.name} holds patient data of {d.clients} clients and {how}.",
                path + [t.hop(t.out[c.id][0])])
        missing = [x for x in d.data_stays_in if x not in c.runs_in]
        if missing and c.kind != "employer":
            wrong = bool(arrival and arrival.team_says == "no patient data")
            add("left_country", c.id, f"{c.name} {'sits' if c.kind == 'person' else 'runs'} in {places(c.runs_in)}. The contract keeps this data in "
                f"{places(missing)}.", path, wrong)
    order = list(RULES)
    return sorted(found.values(), key=lambda f: order.index(f.rule))


def unknown_fields(d: Design) -> list[str]:
    return sorted({x for f in d.flows for x in f.fields} - IDENTIFIERS - CONTENT - SAFE)
