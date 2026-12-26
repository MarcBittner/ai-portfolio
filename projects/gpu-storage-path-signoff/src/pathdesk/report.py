"""One capture and one design in, one answer out: ceilings, plan, gates, messages and the signed sheet."""
import hashlib
import math

from .design import load
from .fixes import files
from .parse import HEADS, BadInput, parse
from .rules import LAYERS, Node, the

EVIDENCE_FOR = {  # finding kind -> the sections that must be there before "gone" means anything
    "gds": {"gds", "modules"}, "acs": {"pci", "gpus", "sysfs"}, "iommu": {"gds"}, "link": {"pci", "gpus", "sysfs"},
    "far": {"pci", "gpus", "sysfs"}, "rate": {"sysfs"}, "loss": {"sysfs"}, "mtu": {"verbs"},
    "pfc-host": {"qos", "sysfs", "netdevs"}, "pfc-switch": {"switch", "sysfs"}, "topology-policy": {"kubelet"}}
VERSION_SECTION = {"driver": "gpus", "kernel": "kernel", "ofed": "ofed"}
SHOWN = {"date": "date -Is", "boot": "uptime -s", "kernel": "uname -r", "ofed": "ofed_info -s",
         "kubelet": "kubelet configz", "switch": "switch config_db.json"}


def r2(x):
    return round(x + 1e-9, 2)


def analyze(design_text, capture_text, promise=None, assume=()):
    design = load(design_text, promise)
    cap = parse(capture_text)
    node = Node(cap, design)
    assume = set(assume) & node.ids
    rates, held, shares = node.ceilings(assume)
    as_captured = node.ceilings()[0]
    steps, wanted, best = node.plan()
    by_id = {f.id: f for f in node.findings}
    plan = [{**view(by_id[i]), "after": r2(after), "alone": r2(alone)} for i, after, alone in steps]
    planned = {p["id"] for p in plan}
    blockers = [view(f) for f in node.findings if f.blocks and f.id not in planned]
    leave = [view(f) for f in node.findings if f.speed and not f.blocks and f.id not in planned]
    gpus = [gpu_row(node, g, rates[g], held[g], shares[g], as_captured[g]) for g in node.pairs]
    changes = check_changes(node)
    gates = check_gates(node, gpus, blockers + [p for p in plan if p["blocks"]], changes)
    open_ids = planned | {b["id"] for b in blockers}
    best_rates, best_held, _ = node.ceilings({f.id for f in node.findings if f.speed})
    out = {
        "name": design.name, "promise": design.promise_gb_s_per_gpu, "needed_ceiling": r2(design.promise_gb_s_per_gpu / design.healthy_run_reaches),
        "reaches": design.healthy_run_reaches, "gpus": gpus, "layers": LAYERS, "plan": plan, "blockers": blockers, "leave": leave,
        "findings": [view(f) for f in node.findings], "changes": changes, "gates": gates,
        "reachable": best >= wanted - 1e-9, "best_promise": math.floor(best * design.healthy_run_reaches * 10 + 1e-6) / 10,
        "design_limit": best_held[min(best_rates, key=best_rates.get)],
        "partners": {k: v.model_dump() for k, v in design.partners},
        "wait_days": max((getattr(design.partners, by_id[i].owner).lead_days for i in open_ids), default=0),
        "files": files(node, open_ids), "versions": {k: v[0] for k, v in cap.versions.items()},
        "captured": cap.captured.isoformat(" ") if cap.captured else None,
        "assumed": sorted(assume), "signable": all(g["ok"] for g in gates) and not assume,
        "fingerprint": fingerprint(design_text, capture_text, design.promise_gb_s_per_gpu),
    }
    out["missing"] = gap_lines(node)
    out["headline"], out["detail"] = headline(out)
    out["messages"] = messages(out)
    return out


def view(f):
    return {"id": f.id, "layer": f.layer, "owner": f.owner, "title": f.title, "why": f.why, "fix": f.fix, "blocks": f.blocks,
            "evidence": [{"line": e.line, "text": e.text.strip()[:300]} for e in f.evidence]}


def fingerprint(design_text, capture_text, promise):
    text = f"{promise:g}\0{design_text}\0{capture_text}"
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:16]


def gpu_row(node, g, rate, held, shares, captured_rate):
    return {"gpu": g, "nic": node.pairs[g], "ceiling": r2(rate), "captured_ceiling": r2(captured_rate), "held_by": held, "measured": node.measured(g),
            "fit": node.fit(g, captured_rate),
            "shares": {k: r2(v) for k, v in shares.items()}}


def check_changes(node):
    """A fix counts when its fault is gone, and stays gone after the node has booted."""
    out = []
    boot = node.cap.boot[0] if node.cap.boot else None
    for when, fid, note, ref in node.cap.changes or []:
        kind, _, what = fid.partition(":")
        needs = {VERSION_SECTION.get(what, "gpus")} if kind == "version" else EVIDENCE_FOR[kind]
        if boot is None or needs & set(node.missing):
            status = "cannot tell"
        elif fid in node.ids:
            status = "lost at reboot" if boot > when else "did not take"
        else:
            status = "held over a reboot" if boot > when else "not proven over a reboot"
        out.append({"id": fid, "when": when.isoformat(" ", "minutes"), "note": note, "status": status, "line": ref.line})
    latest = {c["id"]: i for i, c in enumerate(out)}
    for i, c in enumerate(out):
        if latest[c["id"]] != i:
            c["status"] = "replaced by a later change"
    return out


def check_gates(node, gpus, blockers, changes):
    d = node.design
    short = [g for g in gpus if g["measured"] is None or g["measured"] < d.promise_gb_s_per_gpu]
    odd = [g for g in gpus if g["fit"] != "explained"]
    loose = [c for c in changes if c["status"] in ("lost at reboot", "did not take", "not proven over a reboot", "cannot tell")]
    slowest = min((g["measured"] for g in gpus if g["measured"] is not None), default=None)
    gaps = "; ".join(gap_lines(node))

    def gate(key, ok, label, good, bad):
        return {"key": key, "ok": ok, "label": label, "detail": good if ok else bad}

    if slowest is None:
        speed = "No GPU has a read result."
    else:
        speed = f"{len(short)} of {len(gpus)} GPUs are below {d.promise_gb_s_per_gpu:g} GB/s. The slowest reads {slowest:g}."
    explained = "No result to compare."
    if odd and slowest is not None:
        g = next((g for g in odd if g["measured"] is not None), odd[0])
        if g["fit"] == "unexplained":
            explained = (f"GPU {g['gpu']} reads {g['measured']:g} GB/s under a ceiling of {g['captured_ceiling']:g}, and nothing in the capture "
                         "says why. Blame nobody yet: take perf, dmesg and the storage side's counters during the test.")
        elif g["fit"] == "above the ceiling":
            explained = (f"GPU {g['gpu']} reads {g['measured']:g} GB/s, more than its ceiling of {g['captured_ceiling']:g}. A lab limit in the "
                         "design is too low, or the lines come from different runs.")
        else:
            explained = f"GPU {g['gpu']} has no usable result."
    return [
        gate("captured", not node.missing, "Everything was captured", "Every section is there.", f"Unknown is not a pass. {gaps}."),
        gate("speed", not short, "Every GPU was measured at the promise",
             f"The slowest GPU reads {slowest} GB/s, the promise is {d.promise_gb_s_per_gpu:g}.", speed),
        gate("explained", not odd, "The capture explains each result",
             f"Each result lies between {d.explained_from:.0%} and 102% of its ceiling.", explained),
        gate("blockers", not blockers, "Pause settings, versions and Kubernetes policy are right",
             "A fast run can hide a fault here, so each was checked on its own.",
             "; ".join(b["title"] for b in blockers) + "."),
        gate("reboot", not loose, "Fixes hold after a reboot",
             "Each logged change was still in place after a boot." if changes else "No change was logged.",
             "; ".join(f"{c['id']}: {c['status']}" for c in loose) + "."),
    ]


def gap_lines(node):
    return [f"{SHOWN.get(k, HEADS[k])}: {why}" for k, why in node.missing.items()]


def gaps_in_short(parts):
    more = f"; and {len(parts) - 2} more, see step 2" if len(parts) > 2 else ""
    return "Unknown is not a pass. " + "; ".join(parts[:2]) + more + "."


def headline(o):
    gates = {g["key"]: g for g in o["gates"]}
    measured = [g for g in o["gpus"] if g["measured"] is not None]
    if o["signable"]:
        slow = min(g["measured"] for g in measured)
        return ("Ready to sign", f"Every GPU reads at least {slow:g} GB/s, the promise is {o['promise']:g}. The capture explains it, "
                                 + ("and the fixes held after a reboot." if o["changes"] else "and no change was logged."))
    if not measured:
        return "Do not sign yet", "There is no usable read result. " + gaps_in_short(o["missing"])
    slow = min(measured, key=lambda g: g["measured"])
    if gates["speed"]["ok"]:
        first = next((g for g in o["gates"] if not g["ok"]), None)
        return ("Fast enough, but do not sign yet", first["detail"] if first else "An assumed fix is not a tested fix. Capture again.")
    text = f"The slowest GPU reads {slow['measured']:g} of the promised {o['promise']:g} GB/s. "
    if not o["reachable"]:
        return "Do not sign", text + (f"No fix reaches {o['promise']:g}: {o['layers'][o['design_limit']].lower()} ends first. "
                                      f"The most this design can promise is {o['best_promise']:g}.")
    if o["plan"]:
        first = o["plan"][0]
        owners = len({p["owner"] for p in o["plan"]})
        n = len(o["plan"])
        return "Do not sign", text + (f"{first['title']}. That is for {the(o['partners'][first['owner']]['name'])}. "
                                      f"{n} fix{'es' if n > 1 else ''} from {owners} partner{'s' if owners > 1 else ''} "
                                      f"should get there.")
    return "Do not sign", text + gates["explained"]["detail"]


def messages(o):
    """One note per partner, with only their own work and the lines that prove it."""
    order = {p["id"]: i for i, p in enumerate(o["plan"])}
    out = []
    for owner, partner in o["partners"].items():
        mine = [p for p in o["plan"] + o["blockers"] if p["owner"] == owner]
        if not mine:
            continue
        slow = min((g["measured"] for g in o["gpus"] if g["measured"] is not None), default=None)
        lines = [f"To: {partner['name']}", f"About: {o['name']}, capture of {o['captured'] or 'unknown date'}", "",
                 f"The design promises {o['promise']:g} GB/s of storage reads per GPU."
                 + (f" The slowest GPU reads {slow:g}." if slow is not None else ""), ""]
        for k, p in enumerate(mine, 1):
            lines += [f"{k}. {p['title']}.", f"   {p['why']}"]
            lines += [f"   Capture line {e['line']}: {e['text']}" for e in p["evidence"][:6]]
            if len(p["evidence"]) > 6:
                lines.append(f"   and {len(p['evidence']) - 6} more lines like these.")
            lines.append(f"   What to do: {p['fix']}")
            if p["id"] not in order:
                lines.append("   Effect: no speed change. The design cannot be signed without it.")
            elif order[p["id"]] == 0:
                lines.append(f"   Effect: this comes first. It lifts the slowest GPU to a ceiling of {p['after']:g} GB/s.")
            else:
                before = [q for q in o["plan"][: order[p["id"]]]]
                lines.append(f"   Effect: done alone, the slowest GPU stays at a ceiling of {p['alone']:g} GB/s, because another layer is "
                             f"slower. With the {len(before)} fix{'es' if len(before) > 1 else ''} before it: {p['after']:g} GB/s.")
            lines.append("")
        out.append({"owner": owner, "name": partner["name"], "text": "\n".join(lines).rstrip() + "\n"})
    return out


def sign(design_text, capture_text, promise=None):
    o = analyze(design_text, capture_text, promise)
    if not o["signable"]:
        raise Unsigned(" ".join(f"{g['label']}: no. {g['detail']}" for g in o["gates"] if not g["ok"]))
    rows = [f"| {g['gpu']} | {g['nic']} | {g['measured']:g} | {g['ceiling']:g} | {o['layers'][g['held_by']]} |" for g in o["gpus"]]
    sheet = [f"# Validated design: {o['name']}", "",
             f"Promise: {o['promise']:g} GB/s of storage reads per GPU, {o['promise'] * len(o['gpus']):g} GB/s per node.",
             f"Measured on: {o['captured']}.",
             f"Highest promise this design can carry: {o['best_promise']:g} GB/s, held by: {o['layers'][o['design_limit']]}.",
             f"Fingerprint of design and capture: {o['fingerprint']}", "", "## Versions", "",
             *[f"- {k}: {v}" for k, v in o["versions"].items()], "", "## Results", "",
             "| GPU | NIC | Measured GB/s | Ceiling GB/s | Held by |", "|---|---|---|---|---|", *rows, "",
             "## Known exceptions", "",
             *([f"- {f['title']}. Accepted: the promise is met with it in place." for f in o["leave"]] or ["- None."]), "",
             "## Changes on the way", "",
             *([f"- {c['when']} {c['id']}: {c['note']} ({c['status']})" for c in o["changes"]] or ["- None logged."])]
    return {"fingerprint": o["fingerprint"], "sheet": "\n".join(sheet) + "\n"}


class Unsigned(Exception):
    pass


__all__ = ["BadInput", "Unsigned", "analyze", "sign"]
