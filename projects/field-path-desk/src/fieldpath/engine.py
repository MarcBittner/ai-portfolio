"""Read-path diagnosis: each layer between the job and the storage gets a ceiling in GB/s, the lowest one decides."""
import re

# Lab figures no command prints. A real engagement replaces them with its own measurements.
TCP_CONNECTION_GBS = 2.8
CROSS_SOCKET_GBS = 7.0
SERVICE_MS = 0.6
GO_BACK_WINDOW = 256
EXPLAINED = 0.7
NAME = re.compile(r"^[A-Za-z0-9_.-]{1,32}$")
PATH = re.compile(r"^/[A-Za-z0-9_./-]{0,100}$")


class BadInput(ValueError):
    pass


def sections(text):
    out, cmd = {}, None
    for line in text.splitlines():
        if line.startswith("$ "):
            cmd = line[2:].strip()
            out[cmd] = []
        elif cmd and line.strip():
            out[cmd].append(line.strip())
    return out


def _find(secs, start, what):
    for cmd, lines in secs.items():
        if cmd.startswith(start):
            return cmd, lines
    raise BadInput(f"The evidence has no output of `{what}`. Add a line `$ {what}` with what it printed under it.")


def _number(pattern, text, what):
    m = re.search(pattern, text)
    if not m:
        raise BadInput(f"Could not read {what}.")
    return float(m.group(1))


def parse(text):
    s = sections(text)
    _, mounts = _find(s, "cat /proc/mounts", "cat /proc/mounts")
    mount = next((ln.split() for ln in mounts if len(ln.split()) > 3 and ln.split()[2].startswith("nfs")), None)
    if not mount:
        raise BadInput("`cat /proc/mounts` shows no NFS mount.")
    opts = dict(o.split("=", 1) if "=" in o else (o, "") for o in mount[3].split(","))
    point = mount[1]
    server, _, export = mount[0].partition(":")
    if not (PATH.match(point) and PATH.match(export) and NAME.match(server)):
        raise BadInput("The server, export or mount point has characters this tool does not put into a script.")
    cmd, _ = _find(s, "cat /sys/class/net/", "cat /sys/class/net/IFACE/speed")
    iface = cmd.split("/")[4] if len(cmd.split("/")) > 4 else ""
    if not NAME.match(iface):
        raise BadInput("The interface name is not a plain name.")

    def one(start, what):
        return " ".join(_find(s, start, what)[1])

    speed = _number(r"(\d{3,7})", one(f"cat /sys/class/net/{iface}/speed", f"cat /sys/class/net/{iface}/speed"),
                    "the link speed in Mb/s")
    mtu = _number(r"(\d{3,5})", one(f"cat /sys/class/net/{iface}/mtu", f"cat /sys/class/net/{iface}/mtu"), "the MTU")
    big = one("ping -M do", "ping -M do -s 8972 SERVER")
    rtt = _number(r"= [\d.]+/([\d.]+)/", one("ping -c", "ping -c 20 SERVER"), "the average round trip")
    ahead = _number(r"(\d+)", one("cat /sys/class/bdi/", "cat /sys/class/bdi/DEV/read_ahead_kb"), "read_ahead_kb")
    _, stats = _find(s, "ethtool -S", f"ethtool -S {iface}")
    counters = {k.strip(): int(v) for k, v in (ln.split(":", 1) for ln in stats if ":" in ln) if v.strip().isdigit()}
    nic_node = _number(r"(-?\d+)", one(f"cat /sys/class/net/{iface}/device/numa_node",
                                       f"cat /sys/class/net/{iface}/device/numa_node"), "the NUMA node of the card")
    bind = re.search(r"nodebind:\s*([\d ]+)", one("numactl --show", "numactl --show"))
    fio_cmd, fio_out = _find(s, "fio", "fio ...")

    def arg(name, default):
        m = re.search(rf"--{name}=(\w+)", fio_cmd)
        return m.group(1) if m else default

    size = re.match(r"(\d+)([kKmM]?)$", arg("bs", "4k"))
    if not size:
        raise BadInput("Could not read --bs in the fio command.")
    bs = int(size.group(1)) * {"": 1, "k": 1024, "m": 1024**2}[size.group(2).lower()]
    bw = re.search(r"bw=([\d.]+)\s*([MG])(i?)B/s", " ".join(fio_out))
    if not bw:
        raise BadInput("The fio output has no `bw=...GiB/s` value.")
    unit = (1024 if bw.group(3) else 1000) ** {"M": 2, "G": 3}[bw.group(2)]
    try:
        jobs, depth, direct = int(arg("numjobs", "1")), int(arg("iodepth", "1")), arg("direct", "0") == "1"
        connections = int(opts.get("nconnect") or 1)
    except ValueError:
        raise BadInput("numjobs, iodepth and nconnect must be whole numbers.") from None
    if not (0 < speed <= 1_000_000 and 576 <= mtu <= 9216 and 0 < rtt <= 1000 and 0 <= ahead <= 1_048_576
            and 0 < jobs <= 4096 and 0 < depth <= 4096 and 0 < bs <= 64 * 1024**2 and 0 < connections <= 64):
        raise BadInput("A value is out of range. Check speed, MTU, round trip, read-ahead, fio and nconnect.")
    return {
        "server": mount[0].split(":")[0], "export": mount[0].split(":", 1)[-1], "point": point, "iface": iface,
        "rdma": opts.get("proto") == "rdma", "nconnect": connections, "speed": speed, "mtu": int(mtu),
        "jumbo_ok": not re.search(r"(100% packet loss|\b0 received|too long)", big), "rtt": rtt,
        "read_ahead_kb": int(ahead), "counters": counters, "nic_node": int(nic_node),
        "job_nodes": [int(n) for n in bind.group(1).split()] if bind else [],
        "jobs": jobs, "depth": depth, "direct": direct, "bs": bs,
        "measured": float(bw.group(1)) * unit / 1e9,
    }


def loss_share(e):
    c = e["counters"]
    packets = c.get("rx_packets_phy", 0)
    return min(1.0, c.get("out_of_sequence", 0) / packets) if packets else 0.0


def layers(e):
    """(key, label, ceiling in GB/s, how it was computed), from the job down to the wire."""
    wire = e["speed"] / 8000 * (e["mtu"] - 52) / (e["mtu"] + 38)
    held = e["bs"] * e["depth"] if e["direct"] else e["read_ahead_kb"] * 1024
    flight = e["jobs"] * held
    wait = (e["rtt"] + SERVICE_MS) / 1000
    out = [("inflight", "Bytes the client keeps in flight", flight / wait / 1e9,
            f"{e['jobs']} jobs x {held // 1024} KiB / {wait * 1000:.2f} ms per round")]
    if e["job_nodes"] and e["nic_node"] >= 0 and e["nic_node"] not in e["job_nodes"]:
        out.append(("numa", "Crossing between processor sockets", CROSS_SOCKET_GBS,
                    f"card on node {e['nic_node']}, job bound to node {','.join(map(str, e['job_nodes']))}"))
    if not e["rdma"]:
        out.append(("connections", "TCP connections of the mount", e["nconnect"] * TCP_CONNECTION_GBS,
                    f"nconnect={e['nconnect']} x {TCP_CONNECTION_GBS} GB/s per connection (lab figure)"))
    p = loss_share(e)
    if e["rdma"] and p:
        share = (1 - p) / (1 - p + p * GO_BACK_WINDOW)
        out.append(("loss", "Resends on the RDMA fabric", wire * share,
                    f"{p:.3%} of packets out of order, each resends a window of {GO_BACK_WINDOW}"))
    out.append(("wire", "The network link", wire, f"{e['speed'] / 1000:g} Gb/s at MTU {e['mtu']}, headers taken off"))
    return out


FIXES = {
    "inflight": ("Raise read-ahead on the mount", "customer's Linux team"),
    "numa": ("Run the job on the socket that holds the card", "customer's platform team"),
    "connections": ("Mount with nconnect=16", "customer's storage admin"),
    "loss": ("Turn on priority flow control for the storage class, host and switch", "customer's network team"),
    "mtu": ("Make the switch path carry the host's MTU", "customer's network team"),
}


def apply(e, key):
    e = dict(e)
    if key == "inflight":
        e["read_ahead_kb"] = max(e["read_ahead_kb"], 15360)
        if e["direct"]:
            e["depth"] = max(e["depth"], 16)
    elif key == "numa":
        e["job_nodes"] = [e["nic_node"]]
    elif key == "connections":
        e["nconnect"] = 16
    elif key == "loss":
        e["counters"] = {**e["counters"], "out_of_sequence": 0}
    elif key == "mtu":
        e["jumbo_ok"] = True
    return e


def ceiling(e):
    return min(layers(e), key=lambda x: x[2])


def plan(e):
    steps, now = [], e
    if e["mtu"] > 1500 and not e["jumbo_ok"]:
        now = apply(now, "mtu")
        steps.append(("mtu", ceiling(now)[2]))
    for _ in range(len(FIXES)):
        key = ceiling(now)[0]
        if key not in FIXES:
            break
        after = apply(now, key)
        if ceiling(after)[2] <= ceiling(now)[2] + 1e-9:
            break
        now = after
        steps.append((key, ceiling(now)[2]))
    out = []
    for k, g in steps:
        title, owner = FIXES[k]
        if k == "inflight" and e["direct"]:
            title, owner = "Raise the job's queue depth", "customer's training team"
        if k == "loss" and e["counters"].get("rx_prio3_pause", 0):
            title = "Flow control is on: find the port or queue that still drops the storage class"
        out.append({"key": k, "title": title, "owner": owner, "gbs": round(g, 2)})
    return out


def script(e, keys):
    lines = ["#!/bin/sh", f"# Client changes for {e['point']}. Read it, then run it as root on one node first.", "set -eu"]
    undo = []
    if "inflight" in keys and not e["direct"]:
        lines.append(f'BDI=/sys/class/bdi/$(mountpoint -d {e["point"]})/read_ahead_kb')
        lines.append('echo 15360 > "$BDI"')
        undo.append(f"echo {e['read_ahead_kb']} > /sys/class/bdi/$(mountpoint -d {e['point']})/read_ahead_kb")
    if "inflight" in keys and e["direct"]:
        lines.append("# Direct reads skip read-ahead: raise the job's queue depth to 16 or more in its own settings.")
    if "connections" in keys:
        lines.append(f"# nconnect is set at mount time: stop the jobs that use {e['point']} first.")
        lines.append(f"umount {e['point']}")
        lines.append(f"mount -t nfs -o vers=3,proto=tcp,nconnect=16 {e['server']}:{e['export']} {e['point']}")
        undo.append(f"umount, then mount again with nconnect={e['nconnect']}")
    if "numa" in keys:
        lines.append(f"# Start the job as: numactl --cpunodebind={e['nic_node']} --membind={e['nic_node']} <job command>")
    if "loss" in keys and e["counters"].get("rx_prio3_pause", 0):
        lines.append(f"# Flow control already sends pauses. Compare: ethtool -S {e['iface']} on each hop, before and after a run.")
    elif "loss" in keys:
        lines.append(f"mlnx_qos -i {e['iface']} --pfc 0,0,0,1,0,0,0,0")
        lines.append("# The switch ports need the same priority 3 setting, or nothing changes.")
        undo.append(f"mlnx_qos -i {e['iface']} --pfc 0,0,0,0,0,0,0,0")
    if "mtu" in keys:
        lines.append(f"# Switch side first. Test with: ping -M do -s {e['mtu'] - 28} {e['server']}")
    if len(lines) == 3:
        lines.append("# Nothing to change on the client.")
    return "\n".join(lines + [""] + [f"# Undo: {u}" for u in undo]) + "\n"


def requirement(e, key, limit):
    asks = {
        "inflight": ("The client should warn when read-ahead is too small for the measured round trip",
                     "a mount with read_ahead_kb=128 logs one warning with the value to set"),
        "numa": ("The install check should report a job bound away from the storage card",
                 "the check fails when the card's node is not in the job's node list, and names both"),
        "connections": ("The mount guide should derive nconnect from the link speed",
                        "for a 100 Gb/s client the check proposes nconnect and shows the arithmetic"),
        "loss": ("The install check should refuse an RDMA client on a fabric without flow control",
                 "with out_of_sequence rising and no pause frames, the check fails and names the port"),
        "mtu": ("The install check should test the whole path at the host's MTU",
                "a switch port left at 1500 fails the check before the mount is made"),
    }
    if key not in asks:
        return "No product change to ask for yet: the measurement is not explained by anything read here.\n"
    title, test = asks[key]
    return (f"Title: {title}\n\nSeen: {e['measured']:.2f} GB/s read on {e['point']}; the layers allow "
            f"{limit:.2f} GB/s.\nWhy core engineering: the field can set this by hand once; the next install "
            f"repeats it.\nAcceptance test: {test}.\nReproduce with: fio --rw=read --bs={e['bs'] // 1024}k "
            f"--numjobs={e['jobs']} --iodepth={e['depth']} --direct={int(e['direct'])}\n")


def note(e, limit, steps, explained):
    if e["mtu"] > 1500 and not e["jumbo_ok"]:
        head = "Large packets do not get through the network path, so this setup cannot be relied on as it is."
    elif not explained:
        head = ("We cannot yet say why reads are slow: what we read so far should allow much more. "
                "We are collecting more evidence and are not asking anyone to change anything on a guess.")
        return head + "\n"
    else:
        head = f"Your training reads at {e['measured']:.1f} GB/s. The network link alone can carry about " \
               f"{next(x for x in layers(e) if x[0] == 'wire')[2]:.0f} GB/s."
    if not steps and ceiling(e)[0] == "wire":
        return head + " Reads are at what the link allows; no change is proposed.\n"
    if not steps:
        return head + " The settings we read are not what holds it back; no change is proposed.\n"
    first = steps[0]
    return (f"{head}\nThe first change is: {first['title'].lower()} ({first['owner']}).\n"
            f"After all {len(steps)} change(s) we expect up to {steps[-1]['gbs']:.1f} GB/s. That is a ceiling from "
            "arithmetic, not a promise: we measure again after each change.\n")


def diagnose(text):
    try:
        e = parse(text)
    except BadInput:
        raise
    except ValueError:
        raise BadInput("A number in the evidence cannot be read.") from None
    ls = layers(e)
    key, label, limit, _ = ceiling(e)
    blocked = e["mtu"] > 1500 and not e["jumbo_ok"]
    explained = blocked or EXPLAINED * limit <= e["measured"] <= limit / EXPLAINED
    steps = plan(e) if explained else []
    if blocked:
        verdict = f"Blocked: a {e['mtu']}-byte packet does not reach the storage. Fix that before any tuning."
        key = "mtu"
    elif explained and key == "wire":
        verdict = f"Reads run at what the link allows ({limit:.2f} GB/s possible, {e['measured']:.2f} measured)."
    elif explained:
        verdict = f"Held back by: {label[0].lower() + label[1:]} ({limit:.2f} GB/s possible, {e['measured']:.2f} measured)."
    else:
        verdict = (f"Not explained: the lowest layer read here allows {limit:.2f} GB/s, the job gets "
                   f"{e['measured']:.2f}. Nobody is blamed on this evidence.")
    return {
        "verdict": verdict, "explained": explained, "limit_key": key, "measured": round(e["measured"], 2),
        "layers": [{"key": k, "label": lb, "gbs": round(g, 2), "why": w} for k, lb, g, w in ls],
        "plan": steps, "script": script(e, {s["key"] for s in steps}),
        "requirement": requirement(e, key if explained else None, limit), "note": note(e, limit, steps, explained),
    }


def compare_builds(text):
    """Lines of `test, higher|lower, current runs, candidate runs`; runs separated by spaces."""
    rows = []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split(",")]
        bad = BadInput(f"Line {n} is not `name, higher or lower, current runs, candidate runs`.")
        if len(parts) != 4 or parts[1] not in ("higher", "lower"):
            raise bad
        try:
            old, new = ([float(x) for x in p.split()] for p in parts[2:])
        except ValueError:
            raise bad from None
        if not old or not new or not all(0 < x < 1e12 for x in old + new):
            raise bad
        a, b = sum(old) / len(old), sum(new) / len(new)
        noise = max((max(r) - min(r)) / m for r, m in ((old, a), (new, b)))
        noise = max(noise, 0.02)
        change = (b - a) / a
        gain = change if parts[1] == "higher" else -change
        few = min(len(old), len(new)) < 3
        state = "too few runs" if few else "worse" if gain < -noise else "better" if gain > noise else "same"
        rows.append({"test": parts[0][:60], "current": round(a, 2), "candidate": round(b, 2),
                     "change": f"{change:+.1%}", "noise": f"{noise:.1%}", "state": state})
    if not rows:
        raise BadInput("There is no result line to compare.")
    worse = [r["test"] for r in rows if r["state"] == "worse"]
    short = [r["test"] for r in rows if r["state"] == "too few runs"]
    if worse:
        verdict = f"Hold the build: {', '.join(worse)} got worse by more than the run-to-run noise."
    elif short:
        verdict = f"Not decided: {', '.join(short)} needs at least 3 runs of each build."
    else:
        verdict = "Safe to roll to one more node: nothing got worse by more than the run-to-run noise."
    return {"verdict": verdict, "hold": bool(worse or short), "rows": rows}
