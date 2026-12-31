"""Node events in, on-call answer out. Error budget on healthy GPU node-minutes, burn-rate alerting as in
the Google SRE Workbook, chapter 5."""
import math

PERIOD_MIN = 30 * 24 * 60
LOG_SPAN_MIN = 24 * 60
# (decision, long window, short window, burn rate)
POLICIES = (("page", 60, 5, 14.4), ("page", 360, 30, 6.0), ("ticket", 1440, 120, 1.0))
SIGNALS = {
    "XID79": "GPU fell off the bus",
    "ECC_DBE": "uncorrectable GPU memory error",
    "IB_FLAP": "InfiniBand link flapping",
    "CKPT_SLOW": "checkpoint write stalled",
    "OK": "node healthy again",
}
FAILS_PER_NODE_MONTH = 0.04
REPAIR_DAYS = 5
CHECKPOINT_LIMIT_MIN = 30


class BadInput(ValueError):
    pass


def _log(lines):
    return "\n".join(lines)


SCENARIOS = {
    "gpu": {"title": "GPUs dropping off the bus", "log": _log([
        "-47 gpu-007 leaf-1 XID79", "-41 gpu-023 leaf-2 ECC_DBE", "-33 gpu-051 leaf-4 XID79"])},
    "fabric": {"title": "One leaf switch flapping", "log": _log(
        [f"-{38 - i} gpu-{33 + i:03d} leaf-3 IB_FLAP" for i in range(8)])},
    "storage": {"title": "Checkpoints stalling everywhere", "log": _log(
        [f"-{30 - i} gpu-{n:03d} leaf-{1 + i % 4} CKPT_SLOW" for i, n in enumerate(
            [2, 19, 34, 50, 6, 22, 40, 57, 11, 27, 44, 61])])},
    "blip": {"title": "A short blip", "log": _log([
        "-190 gpu-012 leaf-1 IB_FLAP", "-184 gpu-012 leaf-1 OK"])},
}


def parse(text):
    if not isinstance(text, str) or len(text) > 20000:
        raise BadInput("The log is text of at most 20,000 characters.")
    events = []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        parts = line.split()
        try:
            minute, node, leaf, signal = int(parts[0]), parts[1], parts[2], parts[3].upper()
        except (ValueError, IndexError):
            minute = None
        if minute is None or len(parts) != 4 or signal not in SIGNALS or not -LOG_SPAN_MIN <= minute <= 0 \
                or len(node) > 40 or len(leaf) > 40:
            raise BadInput(f"Line {number} is not 'minute node leaf signal' (minute -1440 to 0, signal one "
                           f"of {', '.join(SIGNALS)}).")
        events.append((minute, node, leaf, signal))
    if not events:
        raise BadInput("The log is empty.")
    return sorted(events, key=lambda e: e[0])


def settings(raw):
    limits = {"nodes": (1, 5000), "spares": (0, 500), "job_nodes": (1, 5000),
              "checkpoint_age": (0, 1440), "target": (50, 99.99)}
    out = {}
    for name, (low, high) in limits.items():
        try:
            value = float(raw[name])
        except (KeyError, TypeError, ValueError):
            raise BadInput(f"Give a number for {name.replace('_', ' ')}.") from None
        if not low <= value <= high:
            raise BadInput(f"{name.replace('_', ' ').capitalize()} must be between {low} and {high}.")
        out[name] = value if name == "target" else int(value)
    if out["job_nodes"] > out["nodes"]:
        raise BadInput("The job cannot need more nodes than the cluster has.")
    return out


def outages(events):
    """[node, leaf, signal, start, end]; end 0 means still broken now."""
    open_, done = {}, []
    for minute, node, leaf, signal in events:
        if signal == "OK":
            if node in open_:
                done.append([*open_.pop(node), minute])
        elif node not in open_:
            open_[node] = (node, leaf, signal, minute)
    return done + [[*o, 0] for o in open_.values()]


def burn(spans, nodes, target, window):
    bad = sum(max(0, end - max(start, -window)) for *_, start, end in spans)
    return round(bad / (nodes * window) / (1 - target / 100), 2)


def diagnose(spans):
    broken = [s for s in spans if s[4] == 0]
    if not broken:
        return {"id": "recovered", "action": "watch",
                "text": "Every node in the log is healthy again.", "nodes": [], "leaf": None}
    names = sorted(s[0] for s in broken)
    leaves = {s[1] for s in broken}
    signals = {s[2] for s in broken}
    for leaf in sorted(leaves):
        on_leaf = sorted(s[0] for s in broken if s[1] == leaf and s[2] == "IB_FLAP")
        if len(on_leaf) >= 3 and 2 * len(on_leaf) > len(broken):
            return {"id": "fabric", "action": "cordon_leaf", "nodes": on_leaf, "leaf": leaf,
                    "text": f"{len(on_leaf)} nodes behind {leaf} flap together: the switch or its uplinks, "
                            "not the nodes."}
    if signals == {"CKPT_SLOW"} and len(leaves) > 1:
        return {"id": "storage", "action": "stagger", "nodes": names, "leaf": None,
                "text": f"{len(names)} nodes on {len(leaves)} leaf switches stall on checkpoint writes: "
                        "the shared storage, not the nodes."}
    if signals <= {"XID79", "ECC_DBE"}:
        return {"id": "hardware", "action": "swap", "nodes": names, "leaf": None,
                "text": f"{len(names)} separate GPU hardware faults: take the nodes out and put spares in."}
    return {"id": "mixed", "action": "escalate", "nodes": names, "leaf": None,
            "text": "The signals do not point to one cause. A person has to look."}


def capacity(cfg):
    """Poisson chance that more nodes are in repair at once than there are spares."""
    mean = cfg["nodes"] * FAILS_PER_NODE_MONTH * REPAIR_DAYS / 30

    def over(k):
        total = sum(math.exp(i * math.log(mean) - mean - math.lgamma(i + 1)) for i in range(k + 1))
        return max(0.0, 1 - total)

    needed = 0
    while over(needed) > 0.01:
        needed += 1
    return {"expected_in_repair": round(mean, 2), "short_chance": round(100 * over(cfg["spares"]), 1),
            "spares_for_99": needed, "free_nodes": cfg["nodes"] - cfg["job_nodes"]}


def analyze(text, raw):
    cfg = settings(raw)
    events = parse(text)
    spans = outages(events)
    if len({s[0] for s in spans}) > cfg["nodes"]:
        raise BadInput("The log names more nodes than the cluster has.")
    rules, decision = [], "none"
    for name, long_, short, limit in POLICIES:
        a = burn(spans, cfg["nodes"], cfg["target"], long_)
        b = burn(spans, cfg["nodes"], cfg["target"], short)
        fires = a > limit and b > limit
        rules.append({"decision": name, "long_min": long_, "short_min": short, "limit": limit,
                      "long_burn": a, "short_burn": b, "fires": fires})
        if fires and decision == "none":
            decision = name
    used = burn(spans, cfg["nodes"], cfg["target"], LOG_SPAN_MIN) * LOG_SPAN_MIN / PERIOD_MIN
    cause = diagnose(spans)
    evidence = [f"{-m} min ago  {n}  {leaf}  {SIGNALS[s]}" for m, n, leaf, s in events]
    return {"decision": decision, "rules": rules, "budget_used_today": round(100 * used, 1),
            "cause": cause, "action": cause["action"], "evidence": evidence,
            "capacity": capacity(cfg), "settings": cfg, "spans": spans}


ACTIONS = {"swap": "Drain and swap in spares", "cordon_leaf": "Cordon the leaf and fix the switch",
           "stagger": "Stagger checkpoints, page storage", "watch": "No action, keep watching",
           "escalate": "Escalate to a person"}


def try_action(result, action):
    """Dry run: nothing is executed."""
    if action not in ACTIONS:
        raise BadInput("Unknown action.")
    cause, cfg = result["cause"], result["settings"]
    if action != result["action"] and action != "escalate":
        where = f" The fault follows {cause['leaf']}, so a new node there flaps too." if cause["leaf"] else ""
        return {"allowed": False, "why": f"Refused: {cause['text']}{where}"}
    names, steps, fixed = cause["nodes"], [], []
    old = cfg["checkpoint_age"] > CHECKPOINT_LIMIT_MIN
    if old and action in ("swap", "cordon_leaf"):
        steps.append(f"Ask the job owner for a checkpoint first: the last one is {cfg['checkpoint_age']} "
                     f"min old (limit {CHECKPOINT_LIMIT_MIN}).")
    if action == "swap":
        fixed = names[:cfg["spares"]]
        for n in fixed:
            steps += [f"kubectl drain {n} --ignore-daemonsets --delete-emptydir-data",
                      f"Join one spare in place of {n}; open a hardware ticket."]
        if len(names) > len(fixed):
            steps.append(f"No spare left for {', '.join(names[len(fixed):])}: cordon, and tell the customer.")
    elif action == "cordon_leaf":
        fixed = names[:cfg["spares"] + cfg["nodes"] - cfg["job_nodes"]]
        steps += [f"kubectl cordon {n}" for n in names]
        steps.append(f"Move the job to {len(fixed)} healthy or spare nodes on other leaves.")
        steps.append(f"Open a network ticket for {cause['leaf']}: check optics, cables, port errors.")
    elif action == "stagger":
        fixed = names
        steps += ["Offset checkpoint start times by rank group.", "Page the storage on-call with write latency.",
                  "Do not drain nodes: they are healthy."]
    elif action == "watch":
        steps.append("Record the blip. Page nobody.")
    else:
        steps.append("Call the secondary on-call with the evidence list.")
    left = len(names) - len(fixed)
    after = round(left / cfg["nodes"] / (1 - cfg["target"] / 100), 2)
    return {"allowed": True, "steps": steps, "left_broken": left, "burn_after": after}


def postmortem(result, tried):
    cfg, cause = result["settings"], result["cause"]
    first = min(s[3] for s in result["spans"])
    lines = [
        "# Postmortem draft (blameless)", "",
        f"- First event: {-first} minutes before this draft. Decision: {result['decision']}.",
        f"- Objective: {cfg['target']}% healthy node-minutes over 30 days.",
        f"- Budget used by the last 24 hours: {result['budget_used_today']}%.",
        f"- Cause (from rules, to be confirmed): {cause['text']}", "", "## Timeline",
        *[f"- {e}" for e in result["evidence"]], "", "## Action (dry run)",
        *([f"- {s}" for s in tried["steps"]] if tried and tried["allowed"] else ["- None tried yet."]),
        "", "## Follow-ups", "- [ ] Who owns the lasting fix, and by when?",
        "- [ ] Did the alert fire early enough? Would a test have caught this?",
    ]
    return "\n".join(lines)
