"""Findings, exceptions and paths for one export, and what must happen before each workload may go."""

from dataclasses import dataclass, field
from datetime import date, timedelta

from . import graph as g
from .estate import SHARED, Estate, Resource
from .register import Control, Design, Exception_, Register
from .rules import CONTROL, RULES, Raw, baseline, change_for, digest_of, images

MAX_ACCOUNTS = 4  # service accounts an intruder may pass through on one path
MAX_PATHS = 300


@dataclass
class Finding:
    id: str
    rule: str
    workload: str
    address: str
    evidence: str
    open: bool = True
    exception: str = ""
    problem: str = ""  # why a recorded exception does not cover it
    targets: list[str] = field(default_factory=list)


@dataclass
class Hop:
    to: str
    text: str
    address: str
    status: str  # design, exception or unapproved
    exception: str = ""
    fix: str = ""
    workload: str = ""


@dataclass
class Path:
    entry: str
    target: str
    target_workload: str
    what: str
    hops: list[Hop]
    verdict: str  # designed, exception, combined, unapproved or review
    exceptions: list[str]
    workloads: set[str]
    exploited: list[str] = field(default_factory=list)

    @property
    def id(self) -> str:
        return "PATH|" + "|".join([self.entry, self.target, *(h.address for h in self.hops)])


@dataclass
class Requirement:
    """Active when all its workloads go. Any one option satisfies it; no option means it cannot be met."""

    id: str
    workloads: frozenset[str]
    options: list[str]


@dataclass
class Fix:
    id: str
    discipline: str
    hours: float
    change: str
    terraform: str
    design: Design | None = None
    control: Control | None = None


@dataclass
class Watch:
    flaw: str
    workload: str
    package: str
    cvss: float
    known_exploited: bool
    reachable: bool
    due: date


@dataclass
class Assessment:
    findings: list[Finding]
    paths: list[Path]
    requirements: list[Requirement]
    fixes: dict[str, Fix]
    watch: list[Watch]
    unscanned: list[str]
    truncated: bool


def plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def exception_problem(e: Exception_, estate: Estate, reg: Register) -> str:
    if not e.owner.strip():
        return f"{e.id} names nobody who accepts the risk"
    if e.approved > reg.cutover:
        return f"{e.id} is approved only after the cutover"
    if e.expires < reg.cutover:
        return f"{e.id} expires {plural((reg.cutover - e.expires).days, 'day')} before cutover"
    length = (e.expires - e.approved).days
    if length > reg.max_exception_days:
        return f"{e.id} runs for {length} days, and the standard allows {reg.max_exception_days}"
    if e.control:
        r = estate.at(e.control.address)
        if r is None or r.get(e.control.field) != e.control.equals:
            return f"{e.id} was approved on a promise that is not in the export: {e.control.text}"
    return ""


def due_date(found: date, cvss: float, exploited: bool, sla: dict[str, int]) -> date:
    band = "known_exploited" if exploited else "critical" if cvss >= 9 else "high" if cvss >= 7 else "other"
    return found + timedelta(days=sla[band])


def assess(estate: Estate, reg: Register) -> Assessment:
    designs = {d.workload: d for d in reg.designs}
    raws = baseline(estate, reg)
    listed = list(dict.fromkeys([w.name for w in reg.workloads] + estate.workloads))
    present = set(estate.workloads)
    all_grants = [x for x in g.grants(estate) if x.readable]
    entries = g.entries(estate, all_grants)
    stores = [s for s in estate.of(*g.STORES) if g.sensitive(s)]
    accounts = {g.email(a): a.workload for a in estate.of("google_service_account") if g.email(a)}
    hosts = estate.of(g.RUN, g.VM, g.CLUSTER)
    for h in hosts:
        for a in g.runs_as(h, estate):
            accounts.setdefault(a, h.workload)

    # Access nobody approved. A workload without a design needs the whole review first.
    broad = {r.address for r in raws if r.rule == "IAM-PROJECT"}
    extra: dict[str, tuple[Resource, list[str]]] = {}
    for grant in all_grants:
        account = grant.member.removeprefix("serviceAccount:")
        design = designs.get(accounts.get(account, grant.resource.workload))
        if design is None or not grant.member.startswith("serviceAccount:") or grant.resource.address in broad:
            continue
        reached = [g.store_key(s) for s in stores if g.opens(grant, s) and g.store_key(s) not in design.access]
        if grant.level == "account" and g.becomes(grant, grant.scope) and grant.scope not in design.act_as:
            reached.append(f"act as {grant.scope}")
        if reached:
            known = extra.setdefault(grant.resource.address, (grant.resource, []))[1]
            known += [x for x in reached if x not in known]
    roles = {x.resource.address: x.role for x in reversed(all_grants)}
    for address, (r, reached) in extra.items():
        role = roles[address]
        raws.append(Raw("ACCESS", r.workload, address, f"{role}: {', '.join(reached)}"))
    for e in entries:
        design = designs.get(e.host.workload)
        if e.how == "balancer" and design and not design.public:
            for r in g.public_grants(all_grants, e.host):
                raws.append(Raw("ACCESS", r.workload, r.address, "open to the internet, and the design does not say public"))
    for name in listed:
        if name in present and name not in designs:
            raws.append(Raw("REVIEW", name, name, "no design on file"))
        elif name not in present:
            raws.append(Raw("NOT-BUILT", name, name, f"no resources under module.{name.replace('-', '_')} in this {estate.kind}"))

    watch, unscanned = flaws(estate, reg, raws, {id(e.host) for e in entries})
    findings, fixes = settle(raws, estate, reg, designs)
    by_address = {(f.rule, f.address): f for f in findings}

    paths, truncated = find_paths(estate, reg, designs, entries, all_grants, stores, accounts, by_address)
    exploited = {(w.workload): w.flaw for w in watch if w.known_exploited} | {f.workload: f.id.split("|")[-1] for f in findings if f.rule == "VULN" and f.open}
    for p in paths:
        p.exploited = [exploited[p.hops[0].workload]] if p.hops[0].workload in exploited else []

    needs: list[Requirement] = []
    for f in findings:
        if f.open:
            options = [f.id] if f.id in fixes else []
            exc = next((e for e in reg.exceptions if e.id == f.exception), None)
            if exc and f"CONTROL|{exc.id}" in fixes:
                options.append(f"CONTROL|{exc.id}")
            needs.append(Requirement(f.id, frozenset({f.workload}), options))
    for p in paths:
        deployed = estate.kind == "state"
        if p.verdict == "combined" or (p.verdict == "unapproved" and deployed):
            # Holding a cutover does not take a deployed service down, so the data itself has to wait.
            who = frozenset({p.target_workload}) if deployed else frozenset(p.workloads)
            needs.append(Requirement(p.id, who, list(dict.fromkeys(h.fix for h in p.hops if h.fix in fixes))))
    return Assessment(findings, paths, needs, fixes, watch, unscanned, truncated)


def flaws(estate: Estate, reg: Register, raws: list[Raw], public: set[int]) -> tuple[list[Watch], list[str]]:
    scans = {digest_of(s.image) or s.image: s for s in reg.scans}
    watch: list[Watch] = []
    unscanned: list[str] = []
    for service in estate.of(g.RUN):
        for image in images(service):
            scan = scans.get(digest_of(image) or image)
            if scan is None:
                if service.workload not in unscanned:
                    unscanned.append(service.workload)
                continue
            for flaw in scan.flaws:
                reachable = id(service) in public
                due = due_date(flaw.found, flaw.cvss, flaw.known_exploited, reg.sla_days)
                if (flaw.known_exploited and reachable) or due < reg.cutover:
                    why = "is exploited in the wild and this service answers the internet" if flaw.known_exploited and reachable else f"was due on {due}"
                    raws.append(Raw("VULN", service.workload, f"{service.address}|{flaw.id}", f"{flaw.id} in {flaw.package} (CVSS {flaw.cvss}) {why}"))
                else:
                    watch.append(Watch(flaw.id, service.workload, flaw.package, flaw.cvss, flaw.known_exploited, reachable, due))
    return watch, unscanned


def settle(raws: list[Raw], estate: Estate, reg: Register, designs: dict[str, Design]) -> tuple[list[Finding], dict[str, Fix]]:
    """Apply the exception register to the findings and price the fixes."""
    findings: list[Finding] = []
    fixes: dict[str, Fix] = {}
    held = list(g.grants(estate))
    seen: set[str] = set()
    recorded = {(e.rule, e.address): e for e in reg.exceptions if not e.withdrawn}
    for raw in raws:
        f = Finding(f"{raw.rule}|{raw.address}", raw.rule, raw.workload, raw.address, raw.evidence)
        if f.id in seen:
            continue
        seen.add(f.id)
        exc = recorded.get((raw.rule, raw.address)) if raw.rule not in {"UNREAD", "REVIEW", "VULN", "NOT-BUILT"} else None
        if exc:
            f.exception, f.problem = exc.id, exception_problem(exc, estate, reg)
            f.open = bool(f.problem)
            if exc.control and "not in the export" in f.problem and estate.at(exc.control.address):
                fid = f"CONTROL|{exc.id}"
                body = f"# {exc.control.address}\n# {exc.control.field} = {exc.control.equals!r}".replace("'", '"')
                fixes[fid] = Fix(fid, CONTROL.discipline, reg.effort.get(fid, CONTROL.hours), f"Build what {exc.id} promised: {exc.control.text}", body, control=exc.control)
        findings.append(f)
        rule = RULES[raw.rule]
        hours = reg.effort.get(f.id, rule.hours)
        if raw.rule == "REVIEW":
            text = f"Hold the design review for {raw.workload}: threat model, access list, conditions"
            fixes[f.id] = Fix(f.id, rule.discipline, hours, text, "# no Terraform change", design=draft_design(raw.workload, estate, held, reg))
        elif change := change_for(raw.rule, raw.address.split("|")[0], estate, reg):
            fixes[f.id] = Fix(f.id, rule.discipline, hours, change.text, change.terraform)
    return findings, fixes


def draft_design(workload: str, estate: Estate, held: list[g.Grant], reg: Register) -> Design:
    """What a review has to accept if the workload stays as it is in the export. Acting as other accounts is never proposed."""
    own = {g.email(a) for a in estate.of("google_service_account") if a.workload == workload}
    own |= {a for h in estate.of(g.RUN, g.VM, g.CLUSTER) if h.workload == workload for a in g.runs_as(h, estate)}
    grants = [x for x in held if x.member.removeprefix("serviceAccount:") in own and x.role not in g.ACT_AS]
    access = [g.store_key(s) for s in estate.of(*g.STORES) if g.sensitive(s) and any(g.opens(x, s) for x in grants)]
    public = any(e.how == "balancer" and e.host.workload == workload for e in g.entries(estate.only(workload), held))
    return Design(workload=workload, approved=reg.as_of, public=public, access=access)


def find_paths(
    estate: Estate,
    reg: Register,
    designs: dict[str, Design],
    entries: list[g.Entry],
    grants: list[g.Grant],
    stores: list[Resource],
    accounts: dict[str, str],
    findings: dict[tuple[str, str], Finding],
) -> tuple[list[Path], bool]:
    out: list[Path] = []
    known: set[str] = set()

    def judged(to: str, text: str, r: Resource, rules: tuple[str, ...], designed: bool, workload: str) -> Hop:
        for rule in rules:
            f = findings.get((rule, r.address))
            if f:
                status = "unapproved" if f.open else "exception"
                return Hop(to, text, r.address, status, "" if f.open else f.exception, f.id, workload)
        return Hop(to, text, r.address, "design" if designed else "unapproved", workload=workload)

    def finish(entry: g.Entry, target: str, owner: str, what: str, hops: list[Hop]) -> None:
        used = list(dict.fromkeys(h.exception for h in hops if h.exception))
        pending = entry.host.workload not in designs
        verdict = "review" if pending else "unapproved" if any(h.status == "unapproved" for h in hops) else "combined" if len(used) > 1 else "exception" if used else "designed"
        involved = {entry.host.workload, owner, *(h.workload for h in hops)} - {SHARED, ""}
        p = Path(entry.host.workload, target, owner, what, hops, verdict, used, involved)
        if p.id not in known:
            known.add(p.id)
            out.append(p)

    for e in entries:
        design = designs.get(e.host.workload)
        rules = {"direct": ("ING-ALL",), "firewall": ("FW-ADMIN",), "balancer": ()}[e.how]
        first = judged(e.host.workload, e.text, e.resource, rules, bool(design and design.public), e.host.workload)
        if e.how == "balancer" and not (design and design.public):
            public = g.public_grants(grants, e.host)
            first.fix = f"ACCESS|{public[0].address}" if public else ""
        reach = g.datacenter_reach(estate, e.host, reg.onprem_ranges)
        if reach:
            hop = judged("data center", "routes to the data center network", e.host, ("SEGMENT",), True, e.host.workload)
            finish(e, "data center", e.host.workload, "systems still in the data center", [first, hop])
        stack: list[tuple[str, list[Hop], tuple[str, ...]]] = [(a, [first], (a,)) for a in g.runs_as(e.host, estate)]
        while stack:
            account, hops, seen = stack.pop()
            if len(out) >= MAX_PATHS:
                return out, True
            owner = accounts.get(account, "")
            holder = designs.get(owner)
            for grant in grants:
                held = grant.member == f"serviceAccount:{account}" or grant.member in g.ANYONE
                if not held:
                    continue
                for s in stores:
                    if g.opens(grant, s):
                        key = g.store_key(s)
                        verb = "may connect to" if g.STORES[s.type] == "sql" else "may read"
                        hop = judged(
                            key,
                            f"{verb} {key} ({grant.role.removeprefix('roles/')})",
                            grant.resource,
                            ("IAM-PROJECT", "ACCESS", "BUCKET-PUBLIC"),
                            bool(holder and key in holder.access),
                            grant.resource.workload,
                        )
                        finish(e, key, s.workload, f"{g.data_class(s)} data in {g.store_id(s)}", [*hops, hop])
                if len(seen) < MAX_ACCOUNTS:
                    for other in accounts:
                        if other not in seen and g.becomes(grant, other):
                            text = f"may act as {other.split('@')[0]} ({grant.role.removeprefix('roles/')})"
                            hop = judged(other.split("@")[0], text, grant.resource, ("IAM-PROJECT", "ACCESS"), bool(holder and other in holder.act_as), grant.resource.workload)
                            stack.append((other, [*hops, hop], (*seen, other)))
    return out, False
