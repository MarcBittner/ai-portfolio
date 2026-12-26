"""The repair patterns: what each one edits, what it costs, and the cheapest set that clears a design."""
import heapq
from collections.abc import Callable
from dataclasses import dataclass
from itertools import count

from .design import MAX_FLOWS, MAX_PARTS, PERSONAL, Design, Flow, Part, clone
from .rules import BOOK, STOPS, VENDORS, WORDS, Finding, Reach, findings, words

PATTERNS = BOOK["patterns"]
MAX_STEPS = 400


@dataclass
class Patch:
    id: str
    pattern: str
    text: str
    edit: Callable[[Design], None]
    per_week: float = 0

    def cost(self, limits) -> tuple[float, float]:
        p = PATTERNS[self.pattern]
        return p["build"], p["minutes"] * self.per_week * limits["weeks"] / 60


def _mark(pairs, mark):
    def edit(d: Design):
        for f in d.flows:
            if (f.src, f.dst) in pairs:
                f.marks = sorted({*f.marks, mark})
    return edit


def _put(part, name, value):
    def edit(d: Design):
        if part in d.parts:
            setattr(d.parts[part], name, value)
    return edit


def _move(part, vendor, model):
    def edit(d: Design):
        d.parts[part].vendor = vendor
        if d.parts[part].kind == "model":
            d.parts[part].version = model
    return edit


def _lookup(part):
    def edit(d: Design):
        new = next(n for n in (f"{part[:20]}_lookup", *(f"lookup_{i}" for i in range(MAX_PARTS + 1))) if n not in d.parts)
        d.parts[new] = Part(kind="rule", name="Exact lookup")
        for f in d.flows:
            if f.dst == part and d.parts[f.src].kind == "data" and PERSONAL & set(d.parts[f.src].holds):
                f.dst = new
        d.flows.append(Flow(src=new, dst=part))
        d.parts[part].task = "write"
    return edit


def candidates(d: Design, f: Finding, limits: dict) -> list[Patch]:
    r, k = Reach(d), f.part
    name, p = d.called(k), d.parts[k]
    out: list[Patch] = []

    def into(labels):
        """The flows into this part that still let one of the labels through."""
        return [x for x in d.flows if x.dst == k and any(
            r.at[x.src] & {lab} and not any(lab in STOPS[m] for m in x.marks) for lab in labels)]

    def patch(pattern, text, edit, on=k, per_week=0):
        out.append(Patch(f"{pattern}:{on}", pattern, text, edit, per_week or 0))

    def mask(labels):
        """Mask where the personal data starts, or on the last step into the part; never where the fields are needed."""
        starts = [x for x in d.flows if set(d.parts[x.src].holds) & labels and r.at[x.dst] & labels and "masked" not in x.marks]
        for where, flows in (("at the source", starts), (f"before {name}", into(labels))):
            if flows and not any("needs_personal" in x.marks for x in flows):
                pairs = {(x.src, x.dst) for x in flows}
                patch("masked", f"Mask the personal fields {where}: {', '.join(d.called(a) for a, _ in sorted(pairs))}",
                      _mark(pairs, "masked"), on="+".join(f"{a}>{b}" for a, b in sorted(pairs)))

    def person(pattern="person_approves"):
        pairs = {(x.src, x.dst) for x in into({"by_model", "stranger"})}
        if pairs:
            patch(pattern, f"A person {'decides' if pattern == 'person_decides' else 'approves'} each run of {name}",
                  _mark(pairs, "person_approves"), per_week=p.per_week)

    if f.standard == "vendor_data":
        need = r.at[k] & set(WORDS) - {"public"}
        for v, info in VENDORS.items():
            if v != p.vendor and need <= set(info["allows"]):
                patch("change_vendor", f"Run {name} at {info['name']}, whose contract allows {words(need) if need else 'this'}",
                      _move(k, v, info["model"]), on=f"{k}={v}")
        if p.vendor in VENDORS and f.labels <= PERSONAL:
            mask(f.labels)
    elif f.standard == "stranger_steers":
        patch("lock_recipient", f"Lock {name} to the address on file", _put(k, "recipient", "on_file"))
        person()
        pairs = {(x.src, x.dst) for x in d.flows if d.parts[x.src].written_by == "stranger" and "fixed_fields" not in x.marks}
        if pairs:
            names = ", ".join(d.called(a) for a, _ in sorted(pairs))
            patch("fixed_fields", f"Read {names} in a separate step that hands on fixed fields only",
                  _mark(pairs, "fixed_fields"), on="+".join(a for a, _ in sorted(pairs)))
        if p.effect == "send":
            mask(f.labels)
    elif f.standard == "money_person":
        patch("lower_limit", f"Set the limit of {name} to ${limits['refund']:g}; larger ones go to the team by hand",
              _put(k, "limit", limits["refund"]))
        person()
    elif f.standard == "people_decision":
        person("person_decides")
    elif f.standard == "marketing_consent":
        pairs = {(x.src, x.dst) for x in d.flows if set(d.parts[x.src].holds) & {"contact", "purchases"}
                 and x.dst in r.came["no_consent"] and not {"consent", "masked"} & set(x.marks)}
        if pairs:
            patch("consent", f"Put the consent filter after {', '.join(d.called(a) for a, _ in sorted(pairs))}",
                  _mark(pairs, "consent"), on="+".join(f"{a}>{b}" for a, b in sorted(pairs)))
    elif f.standard == "keep_days":
        patch("shorter_keep", f"Delete {name} entries after {limits['keep_days']} days",
              _put(k, "keep_days", limits["keep_days"]))
        mask(f.labels)
    elif f.standard == "exact_figure" and len(d.parts) < MAX_PARTS and len(d.flows) < MAX_FLOWS:
        patch("lookup", f"Look the figure up in its own system and let {name} only word it", _lookup(k))
    elif f.standard == "off_switch":
        patch("off_switch", "Add an off switch", lambda d: setattr(d, "off_switch", True), on="system")
    return out


def price(old: Design, d: Design, patches, limits, results) -> dict:
    from .check import repeat_hours
    build = sum(p.cost(limits)[0] for p in patches)
    people = round(sum(p.cost(limits)[1] for p in patches), 1)
    tests = repeat_hours(old, d, results)
    return {"build": build, "people": people, "tests": tests, "total": round(build + people + tests, 1)}


def repairs(old: Design, new: Design, limits: dict, results: list) -> tuple[list[dict], bool]:
    """Cheapest first. Tries patch sets in order of cost, each checked against the whole rule book, and stops when no
    dearer set can win. The second value is False when the search ran out of steps before that."""
    tick = count()
    heap = [(0.0, next(tick), new, ())]
    seen, done, steps = set(), [], 0

    def ranked():
        return sorted(done, key=lambda x: x["hours"]["total"])

    while heap and steps < MAX_STEPS:
        steps += 1
        cost, _, d, used = heapq.heappop(heap)
        if len(done) >= 2 and cost >= ranked()[1]["hours"]["total"]:
            return ranked()[:2], True
        open_now = findings(d, limits)
        if not open_now:
            # A set that contains a finished cheaper one only adds work.
            if not any({p.id for p in x["patches"]} <= {p.id for p in used} for x in done):
                done.append({"patches": used, "design": d, "hours": price(old, d, used, limits, results)})
            continue
        for p in candidates(d, open_now[0], limits):
            ids = frozenset({p.id, *(u.id for u in used)})
            if ids in seen or p.id in {u.id for u in used}:
                continue
            seen.add(ids)
            heapq.heappush(heap, (cost + sum(p.cost(limits)), next(tick), _patched(d, p), (*used, p)))
    if not done and heap:
        done = _step_by_step(old, new, limits, results)
    return ranked()[:2], not heap


def _patched(d: Design, p: Patch) -> Design:
    after = clone(d)
    p.edit(after)
    return after


def _step_by_step(old, new, limits, results) -> list[dict]:
    """For designs with many faults: always take the patch that leaves the fewest open, then the cheapest."""
    d, used = new, ()
    while open_now := findings(d, limits):
        tried = [(len(findings(_patched(d, p), limits)), sum(p.cost(limits)), i, p)
                 for i, p in enumerate(p for f in open_now for p in candidates(d, f, limits))]
        if not tried or min(tried)[0] >= len(open_now):
            return []
        p = min(tried)[3]
        d, used = _patched(d, p), (*used, p)
    return [{"patches": used, "design": d, "hours": price(old, d, used, limits, results)}]
