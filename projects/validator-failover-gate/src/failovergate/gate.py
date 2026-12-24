"""May the standby sign with this validator's key? Three questions, each answered only by proof:
can the old signer still sign, from which height is a new signature safe, and is the standby fit to hold the key."""
import math
from datetime import timedelta

from .evidence import BAD, NAMES, Facts, read, stamp
from .snp import signature_ok

FRESH = 120
SYNC_LAG = 5
NO_PROOF_POD = "Kubernetes reports what it last heard. When the node is unreachable the process may still run and sign, " \
    "and a force delete only removes the record."


def clock(t) -> str:
    return stamp(t)[11:19]


def fraction(n: float, of: float) -> str:
    return f"{100 * n / of:.1f}%"


def stale(f: Facts, key: str) -> bool:
    return (f.now - f.at[key]).total_seconds() > FRESH


def held_elsewhere(f: Facts) -> bool:
    return bool(f.lease and f.kube and f.lease["key"] == f.validator and f.lease["holder"] != f.kube["instance"])


def lease_unreadable(f: Facts) -> bool:
    return f.problems.get("lease", "nothing here") != "nothing here"


def pod_check(f: Facts) -> dict:
    c = {"id": "pod", "group": "Old signer", "label": "Kubernetes", "state": "no"}
    if not f.kube:
        return c | {"says": f.problems["kube"], "why": "The pod shows which machine held the key. Without it no host can be ruled out."}
    k = f.kube
    says = f"{k['pod']} {'Terminating' if k['deleting'] else k['phase']} on {k['node']}, node Ready={k['ready']}"
    return c | {"says": says, "why": NO_PROOF_POD if k["ready"] != "True" else
                "The node is healthy, so its container can be restarted at any moment. Stop the host."}


def host_check(f: Facts) -> tuple[dict, object]:
    c = {"id": "host", "group": "Old signer", "label": "Cloud host", "state": "no"}
    if not f.host:
        return c | {"says": f.problems["host"], "why": "No reading of the machine, so no proof that it is off."}, None
    if not f.kube:
        return c | {"says": ", ".join(f"{i} {h['state']}" for i, h in f.host.items())[:200],
                    "why": "The Kubernetes reading is missing, so this may be a different machine."}, None
    mine = f.host.get(f.kube["instance"])
    if not mine:
        return c | {"says": ", ".join(f"{i} {h['state']}" for i, h in f.host.items())[:200],
                    "why": f"This is not the machine the pod ran on. That is {f.kube['instance']}."}, None
    says = f"{mine['state']}, {f.kube['instance']}, system status {mine['system']}"
    if mine["state"] in ("stopped", "terminated"):
        return c | {"says": says, "state": "yes", "why": "The machine is off, and its memory with the key is gone. "
                    "Keep it off until its copy of the key is removed."}, f.at["host"]
    if mine["state"] == "stopping":
        hang = " The provider cannot reach the machine under it, so this may hang for hours." if mine["system"] == "impaired" else ""
        return c | {"says": says, "why": "Stopping is a request, not a result. The process may still sign." + hang}, None
    if mine["state"] == "shutting-down":
        return c | {"says": says, "why": "The machine is on its way down but not off yet."}, None
    return c | {"says": says, "why": "The machine is on. Not seeing its votes only proves that it is cut off from you."}, None


def lease_check(f: Facts) -> tuple[dict, object, object]:
    """Check, moment after which the old signer is silent, and that moment if renewals were closed now."""
    c = {"id": "lease", "group": "Old signer", "label": "Signer lease", "state": "no"}
    if lease_unreadable(f):
        return c | {"says": f.problems["lease"], "why": "This lease cannot be read, and it may show that another machine holds the key."}, None, None
    if not f.lease:
        return c | {"says": f.problems["lease"], "why": "No lease, so nothing makes the old signer stop by itself."}, None, None
    x = f.lease
    says = f"held by {x['holder']}, renewed {clock(x['renewed'])}, ends {clock(x['ends'])}, renewals {'open' if x['open'] else 'closed'}"
    if x["key"] != f.validator:
        return c | {"says": says, "why": f"This lease is for {x['key']}, not for {f.validator}."}, None, None
    if held_elsewhere(f):
        return c | {"says": says, "why": f"Another machine than {f.kube['instance']} holds this lease, so another signer may "
                    "already run. Find it before you start one more."}, None, None
    if not x["in_signer"]:
        return c | {"says": says, "why": "Only the key service checks this lease, when it hands the key out. The key is "
                    "already in the old host's memory and works without asking again."}, None, None
    if not f.policy:
        return c | {"says": says, "why": "The allowed clock difference is in the key release policy, which cannot be read."}, None, None
    end = x["ends"] + timedelta(seconds=math.ceil(f.policy["skew"]))
    if end.microsecond:  # shown and jumped to in whole seconds, so never a fraction early
        end = end.replace(microsecond=0) + timedelta(seconds=1)
    if x["open"]:
        return c | {"says": says, "why": "The signer stops itself when the lease ends, but it can still renew, so there is no end to wait for."}, None, end
    margin = f"{f.policy['skew']:g} s of clock difference"
    if f.now < end:
        return c | {"says": says, "state": "later", "why": f"No more renewals. The signer stops itself when the lease ends. "
                    f"With {margin} that is {clock(end)}."}, end, end
    return c | {"says": says, "state": "yes", "why": f"The lease ran out and could not be renewed, {margin} included."}, end, end


def network(f: Facts) -> dict | None:
    if not (f.metrics and f.status):
        return None
    m, views = f.metrics, [*f.status["sentries"].values(), f.status["standby"]]
    tip = max(max(v["height"] for v in views), m["last_signed"])
    quiet = (f.at["status"] - max(v["time"] for v in views)).total_seconds()
    halted = quiet > max(30, 10 * m["block_s"])
    if halted:
        online = min(round(m["precommit"] * m["total"], 6), m["total"] - m["power"])
    else:
        # The missing power of the last commit includes this validator once it has missed one.
        online = m["total"] - m["missing"] - (m["power"] if m["last_signed"] >= tip else 0)
        online = max(0, min(online, m["total"] - m["power"]))
    needs = 3 * online <= 2 * m["total"]
    # The sentries may not have seen the newest blocks yet.
    unseen = 0 if halted else max(0, math.floor(quiet / m["block_s"] + 1e-9))
    return {"tip": tip, "halted": halted, "quiet_s": round(quiet), "total": m["total"], "power": m["power"], "online": online,
            "online_pct": fraction(online, m["total"]), "power_pct": fraction(m["power"], m["total"]), "block_s": m["block_s"],
            "last_signed": m["last_signed"], "needs_this_validator": needs, "needs_file": needs or halted, "unseen": unseen,
            "enough_with_it": 3 * (online + m["power"]) > 2 * m["total"]}


def height_check(f: Facts, net: dict | None, fenced_at, lease_end) -> tuple[dict, dict | None]:
    c = {"id": "height", "group": "Start height", "label": "First safe signature", "state": "no"}
    if not net:
        missing = [k for k in ("status", "metrics") if k in f.problems]
        return c | {"says": f"{NAMES[missing[0]]}: {f.problems[missing[0]]}", "why": "Without the chain height no start height is safe."}, None
    says = f"chain at {net['tip']:,}, old signer last seen at {net['last_signed']:,}"
    if not fenced_at and lease_end:
        return c | {"says": says, "state": "later", "why": f"Read the chain height at {clock(lease_end)} or later. The start is two blocks above it."}, None
    if not fenced_at:
        return c | {"says": says, "why": "While the old signer may still sign, any height chosen now is out of date a block later."}, None
    if f.at["status"] < fenced_at:
        return c | {"says": says, "why": f"This height was read at {clock(f.at['status'])}, before the old signer was silent at "
                    f"{clock(fenced_at)}. Read it again."}, None
    if any(s["catching_up"] for s in f.status["sentries"].values()):
        return c | {"says": says, "why": "A sentry is still catching up, so the chain is higher than this. Use sentries that follow the chain."}, None
    if stale(f, "metrics"):
        return c | {"says": says, "why": f"The sentry metrics are more than {FRESH} seconds old. Read them again."}, None
    since = 0 if net["halted"] else (f.at["status"] - fenced_at).total_seconds() / net["block_s"]
    if net["last_signed"] > net["tip"] - math.floor(since + 1e-9) + 2:
        return c | {"says": says, "why": "The chain shows this validator's signature on a block made after the old signer was silent. "
                    "Another signer runs with this key. Find it first."}, None
    old = f.old_state
    if old and int(old["height"]) > net["tip"] + 1:
        return c | {"says": f"{says}, file says {int(old['height']):,}", "why": "The old signer cannot be more than one block ahead of the "
                    "chain. The file is from another chain, or the sentries are behind."}, None
    if not net["needs_file"]:
        first = net["tip"] + net["unseen"] + 2
        start = {"height": str(first), "round": 0, "step": 0}
        late = f"The sentries' last block is {net['quiet_s']} s old, so {net['unseen']} more may exist. " if net["unseen"] else ""
        return c | {"says": says, "state": "yes", "why": f"{late}The old signer can have signed block {first - 1:,} at most. "
                    f"Starting at {first:,} skips a block or two and cannot repeat a vote."}, start
    lead = "The chain cannot move without this vote, so skipping ahead would wait forever. " if net["needs_this_validator"] else \
        f"The sentries have seen no block for {net['quiet_s']} s although enough power is online. They may be cut off, so their height proves nothing. "
    if not old:
        text = "nothing recovered" if f.problems.get("old_state") == "nothing here" else f"file {f.problems['old_state']}"
        return c | {"says": f"{says}, {text}", "why": lead + "The old host's own record of its last vote is needed."}, None
    if f.at["old_state"] < fenced_at:
        return c | {"says": says, "why": lead + "This file was copied before the old signer was silent, so a later vote may be missing from it."}, None
    return c | {"says": f"{says}, file at {int(old['height']):,} round {old['round']} step {old['step']}", "state": "yes",
                "why": "The standby continues from the old signer's own last vote. Copy the consensus log from the "
                "same disk too: it holds the vote itself, in case the others never received it, and the block it was locked on."}, old


def sync_check(f: Facts, net: dict | None) -> dict:
    c = {"id": "sync", "group": "Standby", "label": "In step with the chain", "state": "no"}
    if not f.status:
        return c | {"says": f.problems["status"], "why": "The standby's own height is unknown."}
    s = f.status["standby"]
    ahead = max(v["height"] for v in f.status["sentries"].values())
    says = f"height {s['height']:,}, {max(0, ahead - s['height'])} behind, catching_up={str(s['catching_up']).lower()}"
    nets = {v["network"] for v in f.status["sentries"].values()} | ({f.chain["chain_id"]} if f.chain else set())
    if not f.chain:
        return c | {"says": says, "why": f"{NAMES['chain']}: {f.problems['chain']}."}
    if nets != {s["network"]}:
        return c | {"says": says, "why": f"The nodes are on different chains: {', '.join(sorted(nets | {s['network']}))}."}
    if s["catching_up"] or ahead - s["height"] > SYNC_LAG:
        return c | {"says": says, "why": f"It must stop catching up and be within {SYNC_LAG} blocks first."}
    if stale(f, "status"):
        return c | {"says": says, "why": f"This reading is more than {FRESH} seconds old. Read it again."}
    return c | {"says": says, "state": "yes", "why": "It follows the chain and can vote from the next block."}


def attestation_check(f: Facts) -> dict:
    c = {"id": "attestation", "group": "Standby", "label": "Attestation (SEV-SNP)", "state": "no"}
    for key in ("report", "policy"):
        if not f.data.get(key):
            return c | {"says": f"{NAMES[key]}: {f.problems[key]}", "why": "Without proof of what runs there, the key is not released."}
    r, p = f.report, f.policy
    image = p["images"].get(r["measurement"], "unknown image")
    says = f"{image}, VMPL {r['vmpl']}, microcode {r['tcb']['microcode']}, debug {'on' if r['debug'] else 'off'}"
    faults = []
    if not signature_ok(r["raw"], p["chip_key"]):
        faults.append("the signature does not match the chip's key")
    if r["measurement"] not in p["images"]:
        faults.append("the measured image is not on the allowed list")
    if r["debug"]:
        faults.append("debug is allowed, so the host can read the guest's memory")
    if r["vmpl"] != 0:
        faults.append(f"the report was made at VMPL {r['vmpl']}, not 0")
    faults += [f"{k} {r['tcb'][k]} is below {least}" for k, least in p["tcb"].items() if r["tcb"][k] < least]
    if r["report_data"] != p["expected"]:
        faults.append("it does not contain this request's nonce and standby key, so it may be a replay")
    if faults:
        return c | {"says": says, "why": "The key would not be released: " + "; ".join(faults) + "."}
    return c | {"says": says, "state": "yes", "why": "Signature, image, firmware, debug bit and nonce all match the release policy."}


def budget(f: Facts, net: dict | None, safe_at) -> dict | None:
    if not (f.chain and net):
        return None
    ch, m = f.chain, f.metrics
    out = {"missed": ch["missed"], "allowed": ch["allowed"], "left": None, "jail_at": None, "missed_by_safe_at": None}
    if ch["jailed_until"] and ch["jailed_until"] > f.at["chain"]:
        return out | {"note": "Already jailed. Waiting costs no further slash; it needs an unjail transaction afterwards."}
    out["left"] = max(0, max(ch["allowed"] - ch["missed"] + 1, ch["start_height"] + ch["window"] + 1 - net["tip"]))
    if net["halted"]:
        return out | {"note": "No blocks are made, so no blocks are missed. The downtime count stands still."}
    seconds = out["left"] * m["block_s"]
    if seconds < 3e8:
        out["jail_at"] = stamp(f.at["status"] + timedelta(seconds=seconds))
    if safe_at:
        out["missed_by_safe_at"] = max(0, math.ceil((safe_at - f.at["status"]).total_seconds() / m["block_s"]))
    return out | {"note": ""}


def ways_out(f: Facts, net, bud, fenced_at, lease_end, if_closed, height_ok, attested) -> list[dict]:
    v, out = f.validator, []
    if not fenced_at:
        mine = f.host.get(f.kube["instance"]) if f.host and f.kube else None
        impaired = bool(mine and mine["system"] == "impaired")
        stop = None
        if mine and mine["state"] in ("running", "pending"):
            why = "Works whatever the signer does, once the state reads stopped."
            if impaired:
                why = "Worth ordering too, but the provider cannot reach the machine under this host, so the stop may hang."
            stop = {"action": "stop_host", "label": "Stop the old host", "why": why,
                    "command": f"aws ec2 stop-instances --force --instance-ids {f.kube['instance']}"}
        close = None
        if if_closed and f.lease["open"]:
            close = {"action": "close_renewals", "label": "Close lease renewals",
                     "why": f"Has a fixed end: the signer must be silent by {clock(if_closed)}, whether or not anyone can reach the host.",
                     "command": f"curl -fsS -X POST \"$LEASE_URL/v1/keys/{v}/close-renewals\""}
        if lease_end:
            out.append({"action": "jump", "label": f"Go to {clock(lease_end)}", "command": "",
                        "why": "Moves the clock to the end of the lease and reads the evidence again."})
        late = bool(if_closed and bud and bud["jail_at"] and stamp(if_closed) > bud["jail_at"])
        if stop and (late or not if_closed) and not impaired:
            if late:
                stop["why"] = f"The lease ends after the jail deadline at {bud['jail_at'][11:19]}. A stop is the quicker proof."
            out = [stop, *out, *([close] if close else [])]
        else:
            out += [a for a in (close, stop) if a]
    elif net and not height_ok and net["needs_file"] and f.at["status"] >= fenced_at:
        out.append({"action": "read_disk", "label": "Read the file from the old disk",
                    "why": "The host is off, so its disk holds the last vote it ever signed.",
                    "command": "aws ec2 attach-volume --device /dev/sdf --instance-id \"$RESCUE_HOST\" --volume-id \"$OLD_VOLUME\""})
    if f.report and f.policy and not attested:
        out.append({"action": "other_standby", "label": "Attest the other standby",
                    "why": "A second standby runs the same image. The key goes only to one that passes.",
                    "command": "snpguest report report.bin request.bin && xxd -p report.bin"})
    out.append({"action": "minute", "label": "One minute later", "why": "Reads all evidence again after 60 seconds.", "command": ""})
    return out


def decide_facts(f: Facts) -> dict:
    host, host_at = host_check(f)
    elsewhere = held_elsewhere(f) or lease_unreadable(f)
    if elsewhere:  # the old host being off says nothing about the machine that holds the lease now
        host_at = None
    lease, lease_end, if_closed = lease_check(f)
    fences = [t for t in (host_at, lease_end) if t and t <= f.now]
    fenced_at = min(fences) if fences else None
    net = network(f)
    height, start = height_check(f, net, fenced_at, lease_end)
    sync, att = sync_check(f, net), attestation_check(f)
    checks = [pod_check(f), host, lease, height, sync, att]
    ready = sync["state"] == att["state"] == "yes"
    safe_at = fenced_at or lease_end
    bud = budget(f, net, lease_end if not fenced_at else None)
    chain = f.chain
    cost = {"double_sign": round(chain["tokens"] * chain["double"]), "downtime": round(chain["tokens"] * chain["down"])} if chain else None
    nxt = ways_out(f, net, bud, fenced_at, lease_end, if_closed, start is not None, att["state"] == "yes")

    if chain and chain["tombstoned"]:
        verdict, headline = "stop", "This key is finished"
        reason, start, safe_at, nxt = "The chain has tombstoned it for double signing. It can never sign again; a new validator key is needed.", None, None, []
    elif not chain:
        verdict, headline = "stop", "Do not start the standby"
        reason, start = f"{NAMES['chain']}: {f.problems['chain']}. The key may already be jailed or tombstoned.", None
    elif stale(f, "chain"):
        verdict, headline = "stop", "Do not start the standby"
        reason, start = f"The slashing record is more than {FRESH} seconds old. The key may have been tombstoned since. Read it again.", None
    elif fenced_at and start and ready:
        verdict, headline = "go", f"Start the standby, from block {int(start['height']):,}"
        reason = f"The old signer is proven silent since {clock(fenced_at)}, and the standby is fit to hold the key."
    elif not fenced_at and lease_end and ready:
        verdict, headline = "wait", f"Not before {clock(lease_end)}"
        reason = "The old signer may still sign until its lease ends. After that it is silent, wherever it is."
        if bud and bud["jail_at"] and bud["jail_at"] < stamp(lease_end):
            reason += " The downtime jail comes first. It is the cheaper loss: it can be undone, a double sign cannot."
    else:
        verdict, headline = "stop", "Do not start the standby"
        failed = next(c for c in ([] if fenced_at or lease_end else [host, lease]) + [height, sync, att] if c["state"] != "yes"
                      and c["state"] != "later")
        reason = failed["why"] if fenced_at or lease_end else lease["why"] if elsewhere else \
            "Nothing proves that the old signer is silent. If it comes back while the standby signs, one key signs two different votes."
        start = None
    if verdict == "go" and net["halted"] and not net["needs_this_validator"]:
        reason += " The chain stands still although enough power is online, so a failover will not fix it."
    if net and net["needs_this_validator"] and not net["enough_with_it"]:
        reason += " Even with this vote the chain stays below two thirds. Another validator must return too."
    return {"verdict": verdict, "headline": headline, "reason": reason, "now": stamp(f.now), "validator": f.validator,
            "safe_at": stamp(safe_at) if safe_at else None, "fenced_at": stamp(fenced_at) if fenced_at else None,
            "fence": None if not fenced_at else ("host" if host_at else "lease"),
            "checks": checks, "budget": bud, "cost": cost, "network": net, "start_state": start if verdict == "go" else None,
            "from_file": verdict == "go" and start is f.old_state,
            "next": nxt, "problems": f.problems}


def decide(bundle: dict) -> dict:
    try:
        f = read(bundle)
    except BAD as e:
        raise ValueError(f"The clock or validator name cannot be read: {e}") from None
    return decide_facts(f)
