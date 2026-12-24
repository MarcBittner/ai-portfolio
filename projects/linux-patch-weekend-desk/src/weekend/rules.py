"""What is really open on a host, which kernel it can take, and who goes, waits or stops this weekend."""
import itertools
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta

from .evr import cmp_evr, dist, evr_key, plain
from .parse import Fix, Host, Job, Repo, ScanRow, kshort

STALE_HOURS = 72
BOOT_NEED_MB = 150
PER_WAVE = 4


@dataclass
class Finding:
    host: str
    cve: str
    package: str
    severity: str
    state: str  # patch, reboot, restart, fixed, absent, no_fix
    due: datetime | None
    scanned: bool
    why: str
    fixed_in: str | None = None
    units: list[str] = field(default_factory=list)

    @property
    def open(self) -> bool:
        return self.state in ("patch", "reboot", "restart", "no_fix")


class Known:
    """The vendor's fixes and the scan, sorted once for all hosts."""

    def __init__(self, fixes: list[Fix], scan: list[ScanRow]):
        self.groups: dict[tuple[str, str], list[Fix]] = {}
        for f in fixes:
            self.groups.setdefault((f.cve, f.package), []).append(f)
        self.cves = {f.cve for f in fixes}
        self.rows: dict[str, dict[str, ScanRow]] = {}
        self.due: dict[str, datetime] = {}
        for r in scan:
            self.rows.setdefault(r.host, {})[r.cve] = r
            if r.due and (r.cve not in self.due or r.due < self.due[r.cve]):
                self.due[r.cve] = r.due
        self.builds: dict[tuple[str, str, str], str] = {}

    def fix_for(self, cve: str, package: str, installed: str) -> str:
        """The build that fixes a CVE on this minor release. Another release's lower number proves nothing."""
        key = cve, package, dist(installed)
        if key not in self.builds:
            fixes = [f.evr for f in self.groups[cve, package]]
            same = [e for e in fixes if dist(e) == key[2]]
            self.builds[key] = min(same, key=evr_key) if same else max(fixes, key=evr_key)
        return self.builds[key]


def findings(h: Host, known: Known) -> list[Finding]:
    mine = known.rows.get(h.name, {})
    out, seen = [], set()
    for (cve, pkg), fs in known.groups.items():
        have = h.packages.get(pkg)
        if not have:
            continue
        seen.add(cve)
        row = mine.get(cve)
        due = (row.due if row else None) or known.due.get(cve)
        units: list[str] = []
        if pkg == "kernel-core":
            newest = h.kernels[-1]
            running = newest if h.image else "0:" + (h.running or "")
            fixed = known.fix_for(cve, pkg, running)
            if cmp_evr(running, fixed) >= 0:
                state, why = "fixed", f"{'has' if h.image else 'runs'} {plain(running)}, fixed since {plain(fixed)}"
            elif cmp_evr(newest, fixed) >= 0:
                state, why = "reboot", f"{plain(newest)} is installed, but {plain(running)} is still running"
            else:
                state, why = "patch", f"{'has' if h.image else 'runs'} {plain(running)}, needs {plain(fixed)}"
        else:
            oldest = min(have, key=evr_key)
            fixed = known.fix_for(cve, pkg, oldest)
            units = sorted({u for u, p in h.stale if p == pkg})
            if cmp_evr(oldest, fixed) < 0:
                state, why = "patch", f"has {plain(oldest)}, needs {plain(fixed)}"
            elif units:
                state, why = "restart", f"{plain(oldest)} is on disk, but {', '.join(units)} still runs the old copy"
            else:
                state, why = "fixed", f"has {plain(oldest)}, fixed since {plain(fixed)}"
                if row and row.wants and cmp_evr(oldest.partition(":")[2], row.wants) < 0:
                    why += f"; the scanner looked for {row.wants}, but the vendor put the fix into the older version"
        if state == "fixed" and not row:
            continue
        out.append(Finding(h.name, cve, pkg, fs[0].severity, state, due, bool(row), why, fixed, units))
    for cve, r in mine.items():
        if cve in seen:
            continue
        if cve in known.cves or (r.package and r.package not in h.packages):
            out.append(Finding(h.name, cve, r.package, "", "absent", r.due, True, f"{r.package or 'the package'} is not installed"))
        else:
            out.append(Finding(h.name, cve, r.package, "", "no_fix", r.due, True, "the vendor list has no fix for this CVE yet"))
    return out


@dataclass
class Choice:
    kernel: str | None
    rejected: list[dict]
    unblock: str | None = None


def choose_kernel(h: Host, repo: Repo, needs: list[str]) -> Choice:
    """Newest kernel that clears at least one open CVE and that this host's GPU driver has a module for."""
    floor = min(needs, key=evr_key)
    newest = h.kernels[-1] if h.kernels else floor
    pool = {*repo.kernels, *h.kernels}
    pool = sorted((k for k in pool if cmp_evr(k, floor) >= 0 and dist(k) == dist(newest)), key=evr_key, reverse=True)
    if cmp_evr(newest, floor) >= 0:
        # Already installed and good enough: do not pull in yet another kernel.
        pool = [newest] + [k for k in pool if k != newest]
    rejected = []
    mods = repo.kmods | h.kmods
    for k in pool:
        why = None
        if h.has_gpu and h.dkms:
            if k not in repo.devel:
                why = "no kernel-devel-matched package, so DKMS cannot build the driver"
        elif h.has_gpu and not h.kmods:
            why = "cannot tell how the driver module is delivered on this host"
        elif h.kmods:
            driver = h.module_driver
            if (driver, kshort(k)) not in mods:
                why = f"no kmod-nvidia package for driver {driver}"
        if why is None:
            return Choice(k, rejected)
        rejected.append({"kernel": plain(k), "why": why})
    unblock = None
    if h.kmods and pool:
        other = [(k, d) for k in pool for d, s in sorted(repo.kmods, reverse=True) if s == kshort(k)]
        if other:
            unblock = f"Driver {other[0][1]} has a module for {plain(other[0][0])}. Test the workload on that driver first."
        else:
            unblock = "Wait for the driver vendor to publish a module for a fixed kernel."
    elif not pool:
        unblock = "Sync the repository: it has no kernel for this release that fixes the CVE."
    return Choice(None, rejected, unblock)


@dataclass
class Settings:
    today: datetime
    start: datetime
    hours: float
    next: datetime
    canary_min: int = 90
    wave_min: int = 45

    @property
    def end(self) -> datetime:
        return self.start + timedelta(hours=self.hours)


@dataclass
class Plan:
    host: Host
    findings: list[Finding]
    verdict: str = "none"  # go, decide, later, hold, rebuild, none, unknown, done, failed, rolled_back
    reason: str = ""
    target: str | None = None
    rejected: list[dict] = field(default_factory=list)
    unblock: str | None = None
    steps: list[str] = field(default_factory=list)
    remove_kernel: str | None = None
    upgrade: list[str] = field(default_factory=list)
    restart: list[str] = field(default_factory=list)
    clears: list[str] = field(default_factory=list)
    leaves: list[str] = field(default_factory=list)
    options: list[dict] = field(default_factory=list)
    decision: str | None = None
    later: datetime | None = None
    wave: int | None = None
    canary: bool = False
    lane: str = ""
    gate: str = ""
    latest: Host | None = None

    @property
    def reboot(self) -> bool:
        return self.target is not None

    @property
    def due(self) -> datetime | None:
        return min((f.due for f in self.findings if f.open and f.due), default=None)


def day(d: datetime) -> str:
    return f"{d:%a} {d.day} {d:%b}"


def some(names: list[str]) -> str:
    """A list short enough for a sentence."""
    return ", ".join(names[:3]) + (f" and {len(names) - 3} more" if len(names) > 3 else "")


def by(d: datetime, due: datetime | None) -> bool:
    """A deadline is a day; anything on that day is in time."""
    return due is None or d.date() <= due.date()


def assess(h: Host, known: Known, repo: Repo, jobs: list[Job], s: Settings,
           decision: str | None = None) -> Plan:
    if not h.listed or h.collected is None or (not h.image and not h.running):
        due = min((r.due for r in known.rows.get(h.name, {}).values() if r.due), default=None)
        lead = f" The scan has a deadline of {day(due)} for it." if due else ""
        return Plan(h, [], "unknown", "No usable evidence from this host. Run collect.sh on it." + lead)
    found = findings(h, known)
    p = Plan(h, found)
    age = (s.today - h.collected).total_seconds() / 3600
    if age > STALE_HOURS:
        p.verdict = "unknown"
        p.reason = f"The evidence is {age / 24:.0f} days old. Collect it again before you decide."
        return p
    live = [f for f in found if f.state in ("patch", "reboot", "restart")]
    if not live:
        p.reason = "Nothing to patch."
        false = sum(f.state in ("fixed", "absent") for f in found)
        if false:
            p.reason = f"Nothing to patch. {false} scanner finding{'s are' if false > 1 else ' is'} a false alarm."
        if any(f.state == "no_fix" for f in found):
            p.reason += " One CVE has no vendor fix yet."
        return p

    kernel = [f for f in live if f.package == "kernel-core"]
    others = [f for f in live if f.package != "kernel-core"]
    p.upgrade = sorted({f"{f.package}-{f.fixed_in.partition(':')[2]}" for f in others if f.state == "patch"})
    p.restart = sorted({u for f in others if f.state == "restart" for u in f.units})
    blocked = None
    if kernel:
        c = choose_kernel(h, repo, [f.fixed_in for f in kernel])
        p.rejected, p.unblock = c.rejected, c.unblock
        p.target = c.kernel
        if c.kernel is None:
            blocked = ("The GPU driver has no module for a fixed kernel. After a reboot the cards would be gone."
                       if c.rejected else "No kernel in the repository fixes this on its release.")
        elif c.kernel not in h.kernels and h.boot_free is not None and h.boot_free < BOOT_NEED_MB:
            spare = [k for k in h.kernels if k != "0:" + (h.running or "")]
            if spare:
                p.remove_kernel = spare[0]
                p.steps.append(f"/boot has {h.boot_free} MB free, a kernel needs {BOOT_NEED_MB}: remove {plain(spare[0])} first")
            else:
                p.target = None
                blocked = f"/boot has {h.boot_free} MB free and there is no old kernel to remove."
                p.unblock = "Make room in /boot, then collect again."
    for f in live:
        done = f.package != "kernel-core" or (p.target and cmp_evr(p.target, f.fixed_in) >= 0)
        (p.clears if done else p.leaves).append(f.cve)

    if h.image:
        p.verdict = "hold" if blocked else "rebuild"
        n = len(live)
        p.reason = blocked or f"Every host built from this image starts with {n} open CVE{'s' if n > 1 else ''}. Rebuild it first."
        return p
    if p.target:
        fresh = p.target not in h.kernels
        p.steps.append(f"{'install' if fresh else 'nothing to install; reboot into'} kernel {plain(p.target)}")
        if h.kmods and fresh:
            p.steps.append(f"install kmod-nvidia-{h.module_driver}-{kshort(p.target)} with it")
        elif h.dkms:
            p.steps.append(f"install kernel-devel-matched {plain(p.target)} so DKMS can build the driver")
    if p.upgrade:
        p.steps.append("upgrade " + ", ".join(p.upgrade))
    if p.restart:
        p.steps.append("restart " + ", ".join(p.restart))

    if blocked and not p.clears:
        p.verdict, p.reason = "hold", blocked
        return p
    p.verdict = "go"
    if blocked:
        p.reason = "Only the packages go. The kernel waits: " + blocked
    elif not p.target:
        p.reason = "Patched on disk already. Restart the service, no reboot." if not p.upgrade else "Package upgrade, no reboot."
    elif p.target in h.kernels:
        p.reason = "The fixed kernel is installed but not running. It only needs a reboot."
    elif p.rejected:
        p.reason = f"Not the newest kernel: {p.rejected[0]['why']}. This one works and clears {some(p.clears)}."
        if p.leaves:
            p.reason += f" Still open for now: {some(p.leaves)}."
    else:
        p.reason = "Newest kernel, reboot."
    if p.target:
        conflicts(p, jobs, s, decision)
    return p


def conflicts(p: Plan, jobs: list[Job], s: Settings, decision: str | None) -> None:
    h = p.host
    hit = [j for j in jobs if h.name in j.nodes and (j.end is None or j.end > s.start) and (j.start is None or j.start < s.end)]
    if not hit:
        return
    ends = None if any(j.end is None for j in hit) else max(j.end for j in hit)
    names = ", ".join(f"{j.name} ({j.id})" for j in hit)
    hours = max(((s.start - j.start).total_seconds() / 3600 for j in hit if j.start and j.start < s.start), default=0)
    cost = f"{h.gpus * hours:.0f} GPU-hours ({h.gpus} cards for {hours:.0f} hours)" if h.gpus else f"{hours:.0f} hours of work"
    due = min((f.due for f in p.findings if f.open and f.due and f.cve in p.clears), default=None)
    after = ends + timedelta(hours=1) if ends else None
    next_ok = by(s.next, due)
    opts = {}
    if after and after < s.next:
        late = "" if by(after, due) else f" That is after the deadline of {day(due)}, so it needs an exception."
        margin = f" That is {(due.date() - after.date()).days} days before the deadline." if due and by(after, due) else ""
        slot = ("It is still inside the window, but after its wave: reboot it on its own." if after < s.end
                else "It needs its own reboot slot outside the window.")
        opts["after_job"] = {"label": f"Patch it {day(after)} at {after:%H:%M}, after the job",
                             "effect": f"Nothing is lost. {slot}{margin}{late}"}
    opts["stop"] = {"label": f"Stop the job and patch {day(s.start)}",
                    "effect": f"Loses up to {cost} since the job started, less whatever it has checkpointed."}
    opts["next"] = {"label": f"Leave it for the next window, {day(s.next)}",
                    "effect": "No loss. This host has no deadline." if due is None else "No loss and still before the deadline." if next_ok
                    else f"Misses the deadline of {day(due)}. Needs a signed exception."}
    if next_ok:
        best, why = "next", "it costs nothing" + (" and still meets the deadline" if due else "")
    elif after and after < s.next and by(after, due):
        best, why = "after_job", "it keeps the work and still meets the deadline"
    else:
        best, why = "stop", "every other choice misses the deadline"
    p.options = [{"id": k, **opts[k], "best": k == best, "why": why if k == best else ""}
                 for k in sorted(opts, key=lambda k: k != best)]
    tail = f"runs until {day(ends)} {ends:%H:%M}" if ends else "has no end time"
    p.reason = f"{names} {tail}, past the start of the window."
    p.decision = decision if decision in opts else None
    if p.decision is None:
        p.verdict = "decide"
    elif p.decision == "stop":
        p.reason += " You chose to stop it."
    else:
        p.verdict = "later"
        p.later = after if p.decision == "after_job" else s.next
        p.reason += " You chose to wait for it." if p.decision == "after_job" else " You chose the next window."


def check(before: Host, after: Host, plan: Plan, known: Known) -> tuple[str, str]:
    """Read the evidence taken after the change. Returns (code, sentence); 'pass' only when nothing is wrong."""
    if plan.target:
        want = plan.target.removeprefix("0:")
        if after.running == before.running and after.running != want:
            return "old_kernel", f"It booted the old kernel {after.running} again."
        if after.running != want:
            return "wrong_kernel", f"It runs {after.running}, the plan was {want}."
    if before.has_gpu and (after.gpu_error or not after.driver):
        if any("rejected" in e or "unavailable key" in e for e in after.module_errors):
            return "module_key", "The cards are gone: Secure Boot refused the new driver module, because its signing key is not enrolled."
        return "driver", "The cards are gone: nvidia-smi cannot reach the driver, and the log does not name a cause this desk knows."
    left = [u for u, pkg in after.stale if pkg in {f.package for f in plan.findings}]
    if left:
        return "stale", f"{', '.join(left)} still runs the old library."
    missed = {f.cve for f in findings(after, known) if f.open and f.state != "no_fix"} & set(plan.clears)
    if missed:
        return "open", f"It came back, but {some(sorted(missed))} is still open."
    return "pass", ""


def schedule(plans: list[Plan], after: list[Host], known: Known, s: Settings) -> tuple[list[dict], list[str]]:
    """Put the hosts that go into waves, then let the evidence from each wave open or shut the next."""
    warnings: list[str] = []
    byname = {p.host.name: p for p in plans}
    results: dict[str, list[tuple[str, str, Host]]] = {}
    for a in after:
        p = byname.get(a.name)
        if p is None or p.verdict != "go":
            warnings.append(f"Results for {a.name} were ignored: the plan gives it no place in this window.")
        elif a.collected is None or a.collected < s.start:
            warnings.append(f"Results for {a.name} were ignored: they were collected before the window opened, so they prove nothing.")
        elif not a.listed or (p.target and not a.running):
            warnings.append(f"Results for {a.name} were ignored: the output is incomplete.")
        else:
            code, text = check(p.host, a, p, known)
            if code == "old_kernel" and results.get(a.name) and results[a.name][-1][0] not in ("pass", "old_kernel"):
                code = "rolled_back"
            results.setdefault(a.name, []).append((code, text, a))

    def first_fault(name: str) -> str | None:
        """A host that passes in the end is fine, but an unenrolled key is still missing on the hosts like it."""
        fault = next((c for c, _, _ in results.get(name, []) if c != "pass"), None)
        return None if passed(name) and fault != "module_key" else fault

    def passed(name: str) -> bool:
        return bool(results.get(name)) and results[name][-1][0] == "pass"

    going = [p for p in plans if p.verdict == "go"]
    lanes: dict[str, list[Plan]] = {}
    for p in going:
        if p.target:
            p.lane = lane(p)
            lanes.setdefault(p.lane, []).append(p)
        else:
            p.lane = "no reboot"
    slot: dict[str, int] = {}
    faults: dict[str, list[tuple[str, str]]] = {}

    def run_lane(members: list[Plan], first: int) -> None:
        """One canary, then the rest. A canary that fails for a known reason stops only the hosts that share it."""
        members = sorted(members, key=lambda p: (p.host.pair is not None, p.host.name))
        lead, rest = members[0], members[1:]
        lead.canary = True
        slot[lead.host.name] = first
        fault = first_fault(lead.host.name)
        if fault:
            faults.setdefault(lead.lane, []).append((lead.host.name, fault))
        if passed(lead.host.name) and fault is None:
            for p in rest:
                p.gate = "released"
                slot[p.host.name] = first + 1
        elif fault == "module_key":
            safe = [p for p in rest if p.host.secure_boot is False]
            for p in rest:
                if p not in safe:
                    stop(p, lead.host.name, fault)
            if safe:
                run_lane(safe, first + 1)
                safe[0].gate = "released"
                safe[0].reason += f" Secure Boot is off here, so the fault on {lead.host.name} does not apply. It goes next, alone, as the new canary."
        elif fault:
            for p in rest:
                stop(p, lead.host.name, fault)
        else:
            for p in rest:
                p.gate = "waiting"
                slot[p.host.name] = first + 1

    for members in lanes.values():
        run_lane(members, 1)
    # A host with its own slot after the window, or none yet, takes the same change as its lane.
    for p in plans:
        if p.verdict in ("later", "decide") and p.target:
            for name, fault in faults.get(lane(p), []):
                if fault != "module_key" or p.host.secure_boot is not False:
                    stop(p, name, fault)
                    break
    last_first = 2 if lanes else 1
    for p in going:
        if not p.target:
            slot[p.host.name] = last_first
            p.gate = "released"
        elif p.canary and not p.gate:
            p.gate = "canary"

    pairs: dict[str, list[Plan]] = {}
    for p in going:
        if p.host.pair and p.verdict == "go":
            pairs.setdefault(p.host.pair, []).append(p)
    for group in pairs.values():
        group.sort(key=lambda p: (slot[p.host.name], p.host.name))
        for prev, p in itertools.pairwise(group):
            slot[p.host.name] = max(slot[p.host.name], slot[prev.host.name] + 1)
            if not passed(prev.host.name) and p.gate == "released":
                p.gate = "waiting"

        for p in group:
            bad = next((m.host.name for m in group if m is not p and m.host.name in results and not passed(m.host.name)), None)
            if bad and p.host.name not in results:
                p.verdict, p.gate = "hold", "held"
                back = results[bad][-1][0] == "rolled_back"
                p.reason = f"Its partner {bad} failed" + (" and went back to the old kernel." if back else ". This is the only healthy half of the pair.")
                p.unblock = f"Repair {bad} first."

    order = sorted((p for p in going if p.verdict == "go"),
                   key=lambda p: (slot[p.host.name], p.due or datetime.max, p.host.name))
    waves: list[list[Plan]] = []
    for p in order:
        i = slot[p.host.name] - 1
        if p.host.pair:
            mates = [w for w, ps in enumerate(waves) for q in ps if q.host.pair == p.host.pair]
            i = max([i, *(m + 1 for m in mates)])
        while True:
            while len(waves) <= i:
                waves.append([])
            if len(waves[i]) < PER_WAVE or i == 0:
                break
            i += 1
        waves[i].append(p)

    out, t = [], s.start
    for i, ps in enumerate(waves, 1):
        end = t + timedelta(minutes=s.canary_min if i == 1 else s.wave_min)
        fits = end <= s.end
        for p in ps:
            p.wave = i
            if not fits and p.host.name not in results:
                p.verdict, p.gate, p.later, p.wave = "later", "", s.next, None
                p.reason = f"The window ends at {s.end:%H:%M}, before its turn. Next window {day(s.next)}."
        if fits or any(p.wave for p in ps):
            out.append({"n": i, "start": t, "end": end, "hosts": [p.host.name for p in ps if p.wave]})
        t = end

    for name, rs in results.items():
        p = byname[name]
        code, text, a = rs[-1]
        if p.verdict != "go":
            warnings.append(f"{name} was changed although the plan held it. Check it by hand.")
        a.group, a.vars = p.host.group, p.host.vars
        p.latest = a
        was_open = {(f.cve, f.package) for f in p.findings if f.open}
        seen = findings(a, known)
        for f in seen:
            if f.state == "fixed" and (f.cve, f.package) in was_open:
                f.state = "closed"
        gone = was_open - {(f.cve, f.package) for f in seen}
        seen += [replace(f, state="closed", why="fixed, by the evidence taken after the change")
                 for f in p.findings if (f.cve, f.package) in gone]
        if code not in ("module_key", "driver", "wrong_kernel"):
            p.findings = seen  # those three go back to the old kernel, so nothing on them counts as closed
        if code == "pass":
            p.verdict, p.reason = "done", f"Proved by its own output at {a.collected:%H:%M}."
            left = sorted({f.cve for f in seen if f.open})
            if left:
                p.reason += f" Still open for now: {some(left)}."
        elif code == "rolled_back":
            cause = next((r for r in rs if r[0] not in ("pass", "old_kernel", "rolled_back")), rs[0])
            p.verdict, p.reason = "rolled_back", f"Back in service on {a.running} at {a.collected:%H:%M}. Still open. {cause[1]}"
            p.unblock = key_fix(p) if cause[0] == "module_key" else "Find the cause before the next try."
        else:
            p.verdict, p.reason = "failed", text
            p.unblock = {
                "old_kernel": "Find out why the planned kernel did not start, then plan again.",
                "stale": "Restart what still holds the old library, then collect again.",
                "open": "Install the planned package builds, then collect again.",
            }.get(code, f"Put it back on the old kernel now: {rollback(p)}")
        p.gate = ""
    return out, warnings


def lane(p: Plan) -> str:
    """Hosts that take the same change: the same kernel and the same way to get the GPU module."""
    how = f"GPU driver {p.host.module_driver}, {'DKMS' if p.host.dkms else 'packaged module'}" if p.host.has_gpu else "no GPU"
    return f"{plain(p.target)}, {how}"


def stop(p: Plan, name: str, fault: str) -> None:
    """Hold a host because another one failed in a way that may hit it too."""
    p.gate, p.verdict, p.options, p.later = "held", "hold", [], None
    if fault == "module_key":
        boot = "Secure Boot is on here too" if p.host.secure_boot else "this host did not report whether Secure Boot is on"
        p.reason = f"Same driver module as {name}, and {boot}. It could lose its cards the same way."
        p.unblock = key_fix(p)
    else:
        p.reason = f"{name} went first and failed. The cause is not one that spares this host, so it stays as it is."
        p.unblock = f"Find out what happened on {name}, then plan again."


def rollback(p: Plan) -> str:
    return f"grubby --set-default /boot/vmlinuz-{p.host.running}.{p.host.arch} && systemctl reboot"


def key_fix(p: Plan) -> str:
    return ("Enrol the key that signed the new module (mokutil --import, then confirm at the console during a reboot), "
            "or sign the module with the key this host already trusts.")


def exceptions(plans: list[Plan], s: Settings) -> list[dict]:
    """Findings that will still be open after their deadline, as things stand now."""
    out = []
    for p in plans:
        if p.host.image or p.verdict == "unknown":
            continue
        for f in p.findings:
            if not f.open or f.due is None:
                continue
            clears_now = f.cve in p.clears
            when = s.next
            if clears_now and p.verdict in ("go", "decide"):
                when = s.start
            elif clears_now and p.verdict == "later":
                when = p.later
            if by(when, f.due):
                continue
            if f.state == "no_fix":
                out.append(entry(p, f, "No vendor fix.", "Watch the vendor's advisory list."))
            else:
                out.append(entry(p, f, p.reason, p.unblock or f"Patch it on {day(when)}."))
    return sorted(out, key=lambda e: (e["due"], e["host"], e["cve"]))


def entry(p: Plan, f: Finding, reason: str, milestone: str) -> dict:
    return {"host": p.host.name, "cve": f.cve, "due": f.due, "state": f.why, "reason": reason, "milestone": milestone}
