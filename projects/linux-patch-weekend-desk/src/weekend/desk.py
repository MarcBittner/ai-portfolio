"""From pasted text to one answer. Nothing is kept: the same text always gives the same answer."""
from datetime import timedelta
from pathlib import Path

from . import papers, parse, rules
from .evr import plain
from .parse import Host, InputError

SAMPLE = Path(__file__).parent / "sample"
MAX_HOSTS = 400
MAX_FINDINGS = 30_000


def sample() -> dict:
    read = lambda n: (SAMPLE / n).read_text()
    return {
        "evidence": read("evidence.txt"), "inventory": read("inventory.ini"), "advisories": read("advisories.txt"),
        "repository": read("repository.txt"), "scan": read("scan.csv"), "jobs": read("jobs.txt"),
        "today": "2026-11-12T09:00", "start": "2026-11-14T20:00", "hours": 6, "next": "2026-11-28T20:00",
        "decisions": {}, "after": [],
        "steps": [
            {"label": "Read the canary results", "text": read("after-1-canary.txt")},
            {"label": "Read the rollback of gpu-train-01", "text": read("after-2-rollback.txt")},
            {"label": "Read the results of the other waves", "text": read("after-3-waves.txt")},
        ],
    }


def answer(q: dict) -> dict:
    today = parse.when(q["today"], "Today")
    start = parse.when(q["start"], "Window start")
    nxt = parse.when(q["next"], "Next window")
    if start < today - timedelta(days=1):
        raise InputError("The window starts in the past. Set the window after today's date.")
    if nxt <= start + timedelta(hours=q["hours"]):
        raise InputError("The next window must start after this one ends.")
    s = rules.Settings(today, start, q["hours"], nxt)

    fixes, scan = parse.updateinfo(q["advisories"]), parse.scan(q["scan"])
    if not fixes:
        raise InputError("The advisory list is empty. Without it, nothing can be judged. Run: dnf updateinfo list --with-cve --all")
    keep = {f.package for f in fixes} | {r.package for r in scan} | {"kernel-core"}
    hosts = parse.inventory(q["inventory"])
    warnings = []
    for b in parse.bundles(q["evidence"], keep):
        known = hosts.get(b.name)
        if known is None:
            warnings.append(f"{b.name} is not in the inventory. It is planned without a pair or a GPU count.")
        else:
            b.group, b.vars = known.group, known.vars
        old = hosts.get(b.name)
        if old is None or old.collected is None or (b.collected and b.collected >= old.collected):
            hosts[b.name] = b
    if not hosts:
        raise InputError("There is no host yet. Paste an inventory or the output of collect.sh.")
    if len(hosts) > MAX_HOSTS:
        raise InputError(f"This desk reads at most {MAX_HOSTS} hosts at a time.")
    newer = sum(bool(h.collected and h.collected > today) for h in hosts.values())
    if newer:
        warnings.append(f"The evidence of {newer} host{'s is' if newer > 1 else ' is'} newer than Today. Set Today and the window to your own dates.")
    stray = sorted({r.host for r in scan} - set(hosts))
    if stray:
        warnings.append(f"The scan names hosts this desk does not know: {', '.join(stray[:8])}.")
    repo, jobs = parse.repo(q["repository"]), parse.squeue(q["jobs"])

    known, plans, size = rules.Known(fixes, scan), [], 0
    for h in hosts.values():
        plans.append(rules.assess(h, known, repo, jobs, s, q["decisions"].get(h.name)))
        size += len(plans[-1].findings)
        if size > MAX_FINDINGS:
            raise InputError(f"These hosts have more than {MAX_FINDINGS:,} findings together. Split the fleet.")
    before = {(f.host, f.cve) for p in plans for f in p.findings if f.open}
    seen = {(f.host, f.cve): f for p in plans for f in p.findings if f.scanned}
    missed = {(f.host, f.cve): f for p in plans for f in p.findings if f.open and not f.scanned and not p.host.image}
    after: list[Host] = [h for text in q["after"] for h in parse.bundles(text, keep)]
    waves, more = rules.schedule(plans, after, known, s)
    exc = rules.exceptions(plans, s)
    now_open = {(f.host, f.cve) for p in plans for f in p.findings if f.open}
    count = lambda v: sum(p.verdict == v and not p.host.image for p in plans)
    return {
        "totals": {
            "hosts": sum(not p.host.image for p in plans), "go": count("go"), "decide": count("decide"), "hold": count("hold"),
            "later": count("later"), "none": count("none"), "unknown": count("unknown"), "rebuild": sum(p.verdict == "rebuild" for p in plans),
            "done": count("done"), "failed": count("failed"), "rolled_back": count("rolled_back"),
            "scan_rows": len({(r.host, r.cve) for r in scan}), "false_alarms": len(seen.keys() - before),
            "missed": len(missed), "missed_running": sum(f.state in ("reboot", "restart") for f in missed.values()),
            "open_before": len(before), "open_now": len(now_open), "closed": len(before - now_open),
            "exceptions": len(exc),
        },
        "today": today, "start": start, "end": s.end, "next": nxt,
        "read_after": bool(after),
        "hosts": [host_json(p, s) for p in plans],
        "waves": waves, "exceptions": exc, "warnings": warnings + more,
        "playbook": papers.playbook(plans, waves), "change": papers.change_record(plans, waves, exc, s),
    }


def host_json(p: rules.Plan, s: rules.Settings) -> dict:
    h, seen = p.host, p.latest or p.host
    return {
        "name": h.name, "group": h.group, "pair": h.pair, "image": h.image, "running": h.running,
        "installed": [plain(k) for k in seen.kernels], "collected": seen.collected, "boot_free": seen.boot_free,
        "secure_boot": seen.secure_boot, "driver": seen.driver, "dkms": h.dkms, "gpu": h.has_gpu,
        "verdict": p.verdict, "reason": p.reason, "target": plain(p.target) if p.target else None,
        "rejected": p.rejected, "unblock": p.unblock, "steps": p.steps, "clears": p.clears, "leaves": p.leaves,
        "options": p.options, "decision": p.decision, "later": p.later, "wave": p.wave, "canary": p.canary, "gate": p.gate,
        "lane": p.lane, "due": p.due, "late": bool(p.due and not rules.by(s.start, p.due)),
        "findings": [{"cve": f.cve, "package": f.package, "severity": f.severity, "state": f.state, "due": f.due,
                      "scanned": f.scanned, "why": f.why, "open": f.open} for f in p.findings],
    }
