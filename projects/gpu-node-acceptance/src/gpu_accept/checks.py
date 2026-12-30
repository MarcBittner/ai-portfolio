import math
import re
from collections import Counter


class InputError(ValueError):
    pass


# Example targets for a test plan; a real plan takes them from the vendor reference and the site design.
PLATFORMS = {
    "h100": {"label": "HGX H100", "gpus": 8, "nvlink": 18, "pcie": 5, "nic": 400},
    "b200": {"label": "HGX B200", "gpus": 8, "nvlink": 18, "pcie": 5, "nic": 400},
    "b300": {"label": "HGX B300", "gpus": 8, "nvlink": 18, "pcie": 6, "nic": 800},
}
NICS_PER_NODE = 8
READ_FLOOR = 40
MAX_TEMP = 80
MAX_NODES = 64

NUMBERS = ("gpus", "nvlink", "nccl", "nic", "symerr", "ecc", "temp", "read", "mtu")
FIELDS = ("node", "pcie", "driver", "cuda", "dcgm", "pfc", *NUMBERS)
CHOICES = {"dcgm": ("pass", "fail"), "pfc": ("on", "off")}

SAMPLE = """# made-up results from four newly racked nodes
node=gpu-01 gpus=8 nvlink=18 pcie=gen5x16 driver=570.86 cuda=12.8 nccl=374 nic=400 symerr=0 ecc=0 temp=68 read=46 dcgm=pass
node=gpu-02 gpus=8 nvlink=18 pcie=gen5x8 driver=570.86 cuda=12.8 nccl=231 nic=400 symerr=0 ecc=0 temp=71 read=44 dcgm=pass
node=gpu-03 gpus=7 nvlink=17 pcie=gen5x16 driver=570.86 cuda=12.8 nccl=366 nic=200 symerr=412 ecc=0 temp=69 read=45 dcgm=fail
node=gpu-04 gpus=8 nvlink=18 pcie=gen5x16 driver=560.35 cuda=12.8 nccl=371 nic=400 symerr=0 temp=84 read=43 dcgm=pass
"""

# check: (title, command that shows it, what to do first)
CHECKS = {
    "gpus": ("GPUs seen", "nvidia-smi -L; dmesg | grep -i xid", "Compare the list with the slots, read the XID errors and the BMC event log, then open a vendor case."),
    "nvlink": ("NVLink links up per GPU", "nvidia-smi nvlink --status", "Check that Fabric Manager runs and matches the driver, then reset; a link that stays down is a vendor case."),
    "pcie": ("PCIe generation and width", "nvidia-smi -q -d PCIE; sudo lspci -vv", "Read it under load (idle links train down). Then check BIOS settings, risers and seating."),
    "nccl": ("NCCL all-reduce bandwidth", "NCCL_DEBUG=INFO all_reduce_perf -b 512M -e 8G -f 2 -g 8", "Read the NCCL log for the transport chosen and the GPU to NIC placement before blaming the fabric."),
    "nic": ("Fabric port speed (Gb/s)", "ibstat; ethtool <interface>", "Check the cable or transceiver and the switch port speed; swap with a known good one."),
    "symerr": ("Fabric symbol errors", "perfquery -x; ethtool -S <interface>", "Reseat or replace the cable or transceiver, clear the counters, run the load again."),
    "ecc": ("Uncorrectable ECC errors", "nvidia-smi -q -d ECC", "Stop acceptance for the node and open a vendor case with the counters."),
    "temp": ("Peak GPU temperature under load (C)", "dcgmi dmon -e 150", "Check inlet temperature, airflow or coolant flow and the rack power and cooling budget."),
    "read": ("Storage read throughput (GB/s)", "fio --name=read --rw=read --bs=1M --direct=1", "Check the mount options, the storage network path and whether the client is the limit."),
    "dcgm": ("DCGM diagnostic", "dcgmi diag -r 3", "Read the failing test in the diagnostic output and repair that first."),
    "driver": ("Driver version matches the cluster", "nvidia-smi --query-gpu=driver_version --format=csv", "Bring the node to the cluster image with the provisioning playbook, then retest."),
    "cuda": ("CUDA version matches the cluster", "nvcc --version", "Bring the node to the cluster image with the provisioning playbook, then retest."),
    "mtu": ("Fabric MTU", "ip link show <interface>", "Set the same jumbo MTU on the host and on every switch port in the path."),
    "pfc": ("Priority flow control", "mlnx_qos -i <interface>", "Enable PFC on the RoCE priority on the host and the switches."),
}


def parse(text):
    nodes, seen = [], set()
    for number, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue

        def bad(field, why, number=number):
            raise InputError(f"line {number}: {field[:30]}: {why}")

        node = {}
        for part in line.split():
            key, eq, value = part.partition("=")
            if not eq or not value:
                bad(key, "write it as name=value")
            if key not in FIELDS:
                bad(key, "not a known measurement")
            if key in node:
                bad(key, "given twice")
            if key in NUMBERS:
                try:
                    value = float(value)
                except ValueError:
                    bad(key, "needs a number")
                if not math.isfinite(value) or value < 0:
                    bad(key, "needs a number of 0 or more")
            elif key == "pcie":
                match = re.fullmatch(r"gen(\d)x(\d{1,2})", value.lower())
                if not match:
                    bad(key, "write it like gen5x16")
                value = (int(match[1]), int(match[2]))
            elif key in CHOICES:
                value = value.lower()
                if value not in CHOICES[key]:
                    bad(key, "must be " + " or ".join(CHOICES[key]))
            elif len(value) > 40:
                bad(key, "longer than 40 characters")
            node[key] = value
        if "node" not in node:
            bad("node", "every line needs node=NAME")
        if node["node"] in seen:
            bad("node", "this name is on an earlier line")
        seen.add(node["node"])
        nodes.append(node)
        if len(nodes) > MAX_NODES:
            bad("node", f"at most {MAX_NODES} nodes in one run")
    if not nodes:
        raise InputError("results: no node lines")
    return nodes


def plan(platform, fabric, nccl_floor, read_floor):
    p = PLATFORMS[platform]
    floor = nccl_floor or 0.9 * NICS_PER_NODE * p["nic"] / 8
    rows = {
        "gpus": (f"{p['gpus']}", lambda v: v == p["gpus"]),
        "nvlink": (f"{p['nvlink']}", lambda v: v == p["nvlink"]),
        "pcie": (f"gen{p['pcie']}x16", lambda v: v[0] >= p["pcie"] and v[1] == 16),
        "dcgm": ("pass", lambda v: v == "pass"),
        "nccl": (f"at least {floor:g} GB/s", lambda v: v >= floor),
        "nic": (f"{p['nic']} Gb/s", lambda v: v >= p["nic"]),
        "symerr": ("0", lambda v: v == 0),
        "ecc": ("0", lambda v: v == 0),
        "temp": (f"{MAX_TEMP} C or less", lambda v: v <= MAX_TEMP),
        "read": (f"at least {read_floor:g} GB/s", lambda v: v >= read_floor),
        "driver": ("same on all nodes", None),
        "cuda": ("same on all nodes", None),
    }
    if fabric == "roce":
        rows["mtu"] = ("9000", lambda v: v >= 9000)
        rows["pfc"] = ("on", lambda v: v == "on")
    return rows


def shown(value):
    if isinstance(value, tuple):
        return f"gen{value[0]}x{value[1]}"
    return f"{value:g}" if isinstance(value, float) else str(value)


def evaluate(platform, fabric, text, nccl_floor=None, read_floor=None):
    if platform not in PLATFORMS:
        raise InputError("platform: must be one of " + ", ".join(PLATFORMS))
    if fabric not in ("infiniband", "roce"):
        raise InputError("fabric: must be infiniband or roce")
    nodes = parse(text)
    rows = plan(platform, fabric, nccl_floor, read_floor or READ_FLOOR)
    common = {}
    for key in ("driver", "cuda"):
        counts = Counter(n[key] for n in nodes if key in n).most_common(2)
        tie = len(counts) == 2 and counts[0][1] == counts[1][1]
        common[key] = None if tie or not counts else counts[0][0]

    out = []
    for node in nodes:
        findings = []
        for key, (target, ok) in rows.items():
            title, command, action = CHECKS[key]
            if key not in node:
                found, action = "not measured", "Measure it; a missing result does not pass."
            elif ok is None:
                if node[key] == common[key]:
                    continue
                found = shown(node[key])
                target = common[key] or "one version on all nodes"
            elif ok(node[key]):
                continue
            else:
                found = shown(node[key])
            findings.append({"check": key, "title": title, "found": found, "target": target, "command": command, "action": action})
        out.append({"node": node["node"], "findings": findings})

    passed = sum(not n["findings"] for n in out)
    result = {
        "verdict": "ACCEPT" if passed == len(out) else "HOLD",
        "passed": passed,
        "checks": len(rows),
        "nodes": out,
    }
    result["report"] = report(platform, fabric, rows, result)
    return result


def report(platform, fabric, rows, result):
    lines = [
        "# GPU node acceptance report",
        "",
        "Demo output from made-up or visitor-entered numbers; targets are examples.",
        "",
        f"Platform: {PLATFORMS[platform]['label']}. Fabric: {'RoCEv2' if fabric == 'roce' else 'InfiniBand'}.",
        f"Result: {result['verdict']}, {result['passed']} of {len(result['nodes'])} nodes passed.",
        "",
        "## Test plan",
        "",
        "| Check | Target | Command |",
        "| --- | --- | --- |",
    ]
    lines += [f"| {CHECKS[k][0]} | {t} | `{CHECKS[k][1].replace('|', chr(92) + '|')}` |" for k, (t, _) in rows.items()]
    lines += ["", "## Nodes", ""]
    for n in result["nodes"]:
        lines.append(f"### {n['node']}: {'HOLD' if n['findings'] else 'PASS'}")
        lines += [f"- [ ] {f['title']}: found {f['found']}, target {f['target']}. {f['action']}" for f in n["findings"]]
        lines.append("")
    lines += ["## Sign-off", "", "Engineer: ____  Customer: ____  Date: ____"]
    return "\n".join(lines)
