"""Safeguards as changes to a design. A fix counts only when the changed design passes the same check again."""
from hashlib import sha256
from itertools import combinations, product

from .model import IDENTIFIERS, Component, Design, Flow
from .trace import SMALLEST_GROUP, Trace, check

HOME = "us"
SECOND = "ca"

# Shared safeguards: built once by the architects, then adopted by each project.
SHARED = {
    "gateway": ("Shared model gateway",
                "Takes identifiers out of text for a supplier. The plan assumes that step is tested. Runs in the US."),
    "second_country": ("Second country for shared parts",
                       "Runs the shared parts in Canada as well as in the US."),
    "index": ("Shared search index",
              "Splits by client, and takes the client from the signed token."),
    "sign_in": ("Shared sign-in handover",
                "Passes the signed-in person along every hop to the record. A job with no person gets its own sign-in."),
    "sign_off": ("Shared sign-off queue",
                 "A clinician sees and signs what a model wrote before it enters the record."),
    "report_guard": ("Shared employer report guard",
                     f"Lets out counts only, for groups of {SMALLEST_GROUP} or more."),
}
OWN = {
    "own_agreement": ("Supplier agreement", "Sign a business associate agreement with each supplier in this design."),
    "own_index": ("Own index split", "The team splits its own index by client."),
    "own_sign_in": ("Own sign-in handover", "The team passes the person along its own hops."),
    "own_sign_off": ("Own sign-off step", "The team builds its own approval screen."),
    "own_report_guard": ("Own report guard", "The team adds the small group rule to its own report."),
    "own_country": ("Move our parts", "Move the parts we run into the country the contract names. Suppliers stay put."),
}
FIXES = [*SHARED, *OWN]
# With the shared part in place, the team's own version changes nothing more.
PAIRS_THAT_ADD_NOTHING = [("index", "own_index"), ("sign_in", "own_sign_in"), ("sign_off", "own_sign_off"),
                          ("report_guard", "own_report_guard")]
FOR_RULE = {
    "no_agreement": ("gateway", "own_agreement"),
    "mixed_clients": ("index", "own_index"),
    "lost_identity": ("sign_in", "own_sign_in"),
    "unsigned_write": ("sign_off", "own_sign_off"),
    "employer_sees": ("report_guard", "own_report_guard"),
}

# Architect weeks. `build` once, `adopt` for each project that uses it.
DEFAULT_COSTS = {
    "gateway": {"build": 4, "adopt": 0.5}, "second_country": {"build": 1.5, "adopt": 0},
    "index": {"build": 3, "adopt": 1}, "sign_in": {"build": 3, "adopt": 0.5},
    "sign_off": {"build": 2.5, "adopt": 0.5}, "report_guard": {"build": 2, "adopt": 0.5},
    "own_agreement": {"build": 0, "adopt": 3}, "own_index": {"build": 0, "adopt": 2.5},
    "own_sign_in": {"build": 0, "adopt": 2.5}, "own_sign_off": {"build": 0, "adopt": 2},
    "own_report_guard": {"build": 0, "adopt": 1.5}, "own_country": {"build": 0, "adopt": 3},
}


def _part(id: str, name: str, kind: str, runs_in: list[str], shared: bool, **more) -> Component:
    c = Component(id=id, name=name, kind=kind, run_by="us", runs_in=runs_in, **more)
    c.shared = shared
    return c


def _flow(a: str, b: str, fields: list[str], auth: str = "workload", **more) -> Flow:
    return Flow(source=a, to=b, fields=fields, auth=auth, **more)


def apply_fixes(design: Design, fixes: set[str]) -> Design:
    # Lists inside a part or a hop are replaced below, never changed, so copying one level is enough.
    d = design.model_copy(update={"components": [c.model_copy() for c in design.components],
                                  "flows": [f.model_copy() for f in design.flows]})
    at = [HOME, SECOND] if "second_country" in fixes else [HOME]
    here = list(d.data_stays_in)

    if fixes & {"sign_in", "own_sign_in"}:
        _hand_over_sign_in(d)

    if fixes & {"index", "own_index"}:
        for c in d.components:
            if c.kind in ("index", "store"):
                c.split_by_client = "by_token"
                if "index" in fixes and c.id in Trace(design).came_by:
                    c.runs_in, c.run_by, c.agreement, c.shared = list(at), "us", False, True

    if fixes & {"report_guard", "own_report_guard"}:
        shared = "report_guard" in fixes
        to_employer = [f for f in d.flows if d_kind(d, f.to) == "employer"]
        if to_employer:
            d.components.append(_part("shared_guard", "Employer report guard", "app", at if shared else here, shared,
                                      removes_identifiers="tested"))
            for f in to_employer:
                d.flows += [_flow(f.source, "shared_guard", f.fields, smallest_group=f.smallest_group),
                            _flow("shared_guard", f.to, ["group_counts"], smallest_group=SMALLEST_GROUP)]
                d.flows.remove(f)

    if fixes & {"sign_off", "own_sign_off"}:
        shared = "sign_off" in fixes
        helped = Trace(d).model_helped
        writes = [f for f in d.flows if d_kind(d, f.to) == "records" and f.source in helped]
        if writes:
            d.components += [_part("shared_queue", "Sign-off queue", "app", at if shared else here, shared),
                             _part("shared_signer", "Signing clinician", "person", here, shared)]
            for f in writes:
                f.approval = "person"
            for s in dict.fromkeys(f.source for f in writes):
                d.flows.append(_flow(s, "shared_queue", [x for f in writes if f.source == s for x in f.fields]))
            d.flows.append(_flow("shared_queue", "shared_signer", ["summary"], "person"))

    if "own_agreement" in fixes:
        for c in d.components:
            if c.run_by == "supplier" and c.kind not in ("employer", "person"):
                c.agreement = True

    if "own_country" in fixes:
        for c in d.components:
            if c.run_by == "us" and not c.shared:
                c.runs_in = list(d.data_stays_in)

    if "gateway" in fixes:
        _through_gateway(d, at)
    return d


def d_kind(d: Design, cid: str) -> str:
    return next(c.kind for c in d.components if c.id == cid)


def _hand_over_sign_in(d: Design):
    t = Trace(d)
    for f in d.flows:
        for rec, other in ((f.source, f.to), (f.to, f.source)):
            if t.by_id[rec].kind != "records" or t.by_id[other].kind in ("records", "index", "store", "log"):
                continue
            if other not in t.person_near:
                f.auth = "workload" if f.auth in ("shared_key", "none") else f.auth
                continue
            f.auth = "person"
            back = t.person_near[other]
            while back:
                back.auth = "person"
                back = t.person_near[back.source]


def _through_gateway(d: Design, at: list[str]):
    t = Trace(d)
    behind = {}
    for f in d.flows:
        dst = t.by_id[f.to]
        abroad = any(x not in dst.runs_in for x in d.data_stays_in)
        if (t.carries(f) and dst.run_by == "supplier" and dst.kind not in ("employer", "person")
                and t.by_id[f.source].run_by == "us" and (not dst.agreement or abroad) and not f.needs_identity):
            behind[f.source, f.to] = True
    if not behind:
        return
    d.components.append(_part("shared_gateway", "Shared model gateway", "gateway", at, True,
                              removes_identifiers="tested"))
    flows = []
    for f in d.flows:
        if (f.source, f.to) in behind and not f.needs_identity:
            clean = [x for x in f.fields if x not in IDENTIFIERS] or ["request_id"]
            flows += [_flow(f.source, "shared_gateway", f.fields, f.auth), _flow("shared_gateway", f.to, clean)]
        elif (f.to, f.source) in behind:
            flows += [_flow(f.source, "shared_gateway", f.fields), _flow("shared_gateway", f.to, f.fields)]
        else:
            flows.append(f)
    d.flows = flows


def clearing_sets(d: Design) -> list[frozenset[str]]:
    """Every smallest set of fixes after which the check finds nothing."""
    # Only a fingerprint of the design is remembered, not its text.
    key = sha256(d.model_dump_json(exclude={"name", "hours_returned_per_week"}).encode()).digest()
    found = known.get(key)
    if found is None:
        found = _search(d)
        if len(known) >= 256:
            known.clear()
        known[key] = found
    return found


known: dict[bytes, list[frozenset[str]]] = {}


def _search(d: Design) -> list[frozenset[str]]:
    rules = {f.rule for f in check(d)}
    if not rules:
        return [frozenset()]
    # Each broken rule needs at least one of its own fixes; the country fixes may be needed on top of them.
    choices = [[c for n in (1, 2) for c in combinations(FOR_RULE[r], n) if c not in PAIRS_THAT_ADD_NOTHING]
               for r in FOR_RULE if r in rules]
    country = [()]
    if "left_country" in rules or d.data_stays_in != [HOME]:
        extra = ("own_country", "second_country", "gateway", "index")
        country = [c for n in range(5) for c in combinations(extra, n)]
    options = {frozenset(x for part in pick for x in part) for pick in product(*choices, country)}
    good: list[frozenset[str]] = []
    for s in sorted(options, key=len):
        if not any(g <= s for g in good) and not check(apply_fixes(d, set(s))):
            good.append(s)
    return good
