"""Fixed rules: each case names its cause only with the lines that show it."""
import re

from .parse import KNOWN, TABLES, sections, table

GATE = ("version", "operators", "nodes", "pools", "pdbs", "multipath", "sel")


def ev(row_or_line) -> dict:
    if isinstance(row_or_line, dict):
        return {"line": row_or_line["_line"], "text": row_or_line["_text"]}
    number, text = row_or_line
    return {"line": number, "text": " ".join(text.split())}


def grep(found, key, pattern) -> list[tuple[int, str]]:
    return [(n, t) for n, t in found.get(key, []) if re.search(pattern, t)]


def case(ident, severity, owner, title, cause, evidence, commands, fix, blocks, symptoms=()):
    return {"id": ident, "severity": severity, "owner": owner, "title": title, "cause": cause,
            "evidence": [ev(e) for e in evidence], "symptoms": [ev(s) for s in symptoms],
            "commands": commands, "fix": fix, "blocks_upgrade": blocks}


def analyse(text: str) -> dict:
    found, unknown = sections(text)
    rows = {k: table(k, v) for k, v in found.items() if k in TABLES}
    cases, explained = [], set()

    degraded = [r for r in rows.get("operators", []) if r["DEGRADED"] == "True" or r["AVAILABLE"] == "False"]
    not_ready = [r for r in rows.get("nodes", []) if "NotReady" in r["STATUS"]]

    paths = grep(found, "multipath", r"\b(failed|faulty)\b")
    if paths:
        luns = grep(found, "multipath", r"\bdm-\d+")
        kernel = grep(found, "kernel", r"rport|FC Link Down|I/O error|remaining active paths")
        slow = grep(found, "events", r"(?i)etcd.*(leader|fsync|took too long|slow)|LeaderElection")
        symptoms = [r for r in degraded if slow and r["NAME"] in ("etcd", "kube-apiserver", "openshift-apiserver")]
        explained.update(r["NAME"] for r in symptoms)
        hosts = sorted({m.group(1) for _, t in paths if (m := re.search(r"(\d+):\d+:\d+:\d+", t))})
        side = "failed paths are spread over several SCSI hosts: look at the array first"
        if len(hosts) == 1:
            side = f"every failed path is on SCSI host {hosts[0]}: one HBA port, cable or switch fabric"
        knock = ", which delay writes; etcd needs fast writes, so the API operators report trouble"
        chain = "Lost storage paths" + (knock if slow else "")
        cases.append(case(
            "san-paths", "high", "HPE (storage and fabric)", "SAN paths are down",
            f"{chain}. Here {side}.", [*luns[:1], *paths, *kernel[:4]],
            ["multipath -ll", "cat /sys/class/fc_host/host*/port_state",
             "journalctl -k | grep -E 'lpfc|qla2xxx|rport'"],
            ["Check the optics, cable and switch port of the failed HBA port; do not reboot the node yet.",
             "Ask HPE to read the array and switch logs for the same minutes.",
             "Once all paths are active, watch etcd fsync latency before calling the case closed."],
            True, [*symptoms, *slow[:3]]))

    memory = grep(found, "sel", r"(?i)uncorrectable ecc")
    if memory:
        logged = grep(found, "kernel", r"(?i)mce|hardware error|EDAC")
        hit = [r for r in not_ready if len(not_ready) == 1 or any(r["NAME"] in t for _, t in logged)]
        explained.update(r["NAME"] for r in hit)
        dimm = next((m.group(1) for _, t in memory if (m := re.search(r"(DIMM[ _]?\w+)", t))), "the module named")
        cases.append(case(
            "memory", "high", "HPE (server hardware)", f"Uncorrectable memory error on {dimm}",
            "A hardware memory fault. The operating system cannot repair it; the server stops or restarts.",
            [*memory, *logged[:3]],
            ["ipmitool sel elist", "oc adm cordon <node>",
             "oc adm drain <node> --ignore-daemonsets --delete-emptydir-data"],
            ["Keep the node cordoned so no work returns to it.", f"Open an HPE case and ask for {dimm} to be replaced.",
             "After the swap, run the vendor memory test, then uncordon."], True, hit))

    stuck = [r for r in rows.get("pdbs", []) if r["ALLOWED DISRUPTIONS"] == "0"]
    drain = grep(found, "events", r"(?i)cannot evict|disruption budget|failed to drain")
    updating = [r for r in rows.get("pools", []) if r["UPDATING"] == "True" or r["DEGRADED"] == "True"]
    for r in stuck:
        named = [e for e in drain if r["NAME"] in e[1] or r["NAMESPACE"] in e[1]]
        cases.append(case(
            f"pdb-{r['NAMESPACE']}-{r['NAME']}", "high" if named and updating else "medium", "Application owner",
            f"Disruption budget {r['NAMESPACE']}/{r['NAME']} allows no eviction",
            "The node drain waits for a pod that may not be evicted, so the machine config update cannot move on."
            if named and updating else "Any drain of a node running these pods will wait.",
            [r, *named[:3]],
            [f"oc -n {r['NAMESPACE']} get pdb {r['NAME']} -o yaml", f"oc -n {r['NAMESPACE']} get pods -o wide"],
            ["Ask the application owner to add a healthy replica or relax the budget for the window.",
             "Do not force-delete the pod without the owner's yes."], True, updating if named else []))

    nic = []
    link_lines = found.get("links", [])
    name, column = "", None
    for number, line in link_lines:
        if m := re.match(r"\d+: ([^:@]+)", line):
            name, column = m.group(1), None
        elif re.match(r"\s+(RX|TX):", line):
            column = line.split()
        elif column and len(cells := line.split()) >= 3 and cells[2].isdigit():
            if int(cells[2]) > 100:
                nic.append((number, f"{name} {column[0]} errors={cells[2]}"))
            column = None
    if nic:
        ports = sorted({t.split()[0] for _, t in nic})
        cases.append(case(
            "nic-errors", "medium", "Customer network team", f"Frame errors on {', '.join(ports)}",
            "Damaged frames on one link point at the cable, optic or switch port rather than at the cluster.",
            [*nic, *grep(found, "kernel", r"(?i)link is (down|up)|bond\d")[:4]],
            [f"ethtool -S {ports[0]}", f"ethtool -m {ports[0]}", "cat /proc/net/bonding/bond0"],
            ["Ask the network team for the switch port counters for the same hours.",
             "Replace the optic or cable, then confirm the counter stops rising."], False))

    pinned = [r for r in rows.get("vms", []) if r["LIVE-MIGRATABLE"] == "False"]
    if pinned:
        cases.append(case(
            "vm-pinned", "medium", "Us, with the VM owner", f"{len(pinned)} virtual machine(s) cannot live-migrate",
            "A drain cannot move these machines; each must be shut down, or its disks and devices changed.",
            pinned,
            [f"oc -n {pinned[0]['NAMESPACE']} get vmi {pinned[0]['NAME']} -o jsonpath='{{.status.conditions}}'"],
            ["Agree a shutdown window with each owner, or move the disk to ReadWriteMany storage."], True))

    drifted = [r for r in rows.get("gitops", []) if r["SYNC STATUS"] != "Synced" or r["HEALTH STATUS"] != "Healthy"]
    if drifted:
        cases.append(case(
            "gitops", "low", "Us", "Argo CD applications differ from Git or are unhealthy",
            "What runs is not what Git says. A change made by hand will be undone, or is waiting to be.",
            drifted, ["argocd app diff " + drifted[0]["NAME"], "argocd app history " + drifted[0]["NAME"]],
            ["Put the wanted change in Git, or revert it; do not leave a hand edit in place."], False))

    lost = [r for r in rows.get("clusters", []) if r["AVAILABLE"] != "True"]
    if lost:
        cases.append(case(
            "acm", "medium", "Us", f"ACM has lost contact with {', '.join(r['NAME'] for r in lost)}",
            "The hub gets no answer from the cluster's agent. The cluster may be fine and only unreachable.",
            lost, ["oc get managedcluster " + lost[0]["NAME"] + " -o yaml",
                   "oc -n open-cluster-management-agent get pods   # on the managed cluster"],
            ["Check the network path from the managed cluster to the hub API, then the klusterlet pods."], False))

    rest_nodes = [r for r in not_ready if r["NAME"] not in explained]
    rest_ops = [r for r in degraded if r["NAME"] not in explained]
    drained = any(c["id"].startswith("pdb-") and c["symptoms"] for c in cases)
    rest_pools = [r for r in updating if r["DEGRADED"] == "True" or not drained]
    if rest_nodes or rest_ops or rest_pools:
        cases.append(case(
            "unexplained", "high", "Red Hat (if the next commands show no cause)", "Trouble with no proven cause yet",
            "The pasted output shows the trouble but not why. No cause is named without lines that show it.",
            [*rest_nodes, *rest_ops, *rest_pools],
            [*(f"oc describe node {r['NAME']}" for r in rest_nodes),
             *(f"oc describe co {r['NAME']}" for r in rest_ops),
             *(f"oc describe mcp {r['NAME']}" for r in rest_pools), "oc adm must-gather"],
            ["Run these, paste their findings into the case, and collect must-gather before changing anything."], True))

    cases.sort(key=lambda c: ["high", "medium", "low"].index(c["severity"]))
    missing = [f"$ {KNOWN[k]}" for k in GATE if not found.get(k)]
    blockers = [c["title"] for c in cases if c["blocks_upgrade"]]
    verdict = "NO-GO" if blockers else "NOT DECIDED" if missing else "GO"
    return {"cases": cases, "gate": {"verdict": verdict, "blockers": blockers, "missing": missing},
            "read": [f"$ {KNOWN[k]}" for k in found], "not_read": unknown}


def ticket(customer: str, result: dict) -> dict:
    cases = result["cases"]
    if not cases:
        return {"vendor": "", "customer": f"Hello {customer},\n\nThe checks we ran found no fault. "
                f"Upgrade gate: {result['gate']['verdict']}.\n"}
    top = cases[0]
    lines = "\n".join(f"  line {e['line']}: {e['text']}" for e in [*top["evidence"], *top["symptoms"]][:10])
    head = f"Owner: {top['owner']}\nSeverity: {top['severity']}\nSummary: {top['title']}"
    vendor = (f"{head}\n\n"
              f"What we see: {top['cause']}\n\nEvidence:\n{lines}\n\n"
              f"Commands to run next:\n" + "\n".join(f"  {c}" for c in top["commands"])
              + "\n\nPlease confirm the cause or tell us which logs you need.\n")
    others = f" We are also tracking {len(cases) - 1} further item(s)." if len(cases) > 1 else ""
    update = (f"Hello {customer},\n\nWhat happened: {top['title']}.\nWhat it means: {top['cause']}\n"
              f"What we do next: {top['fix'][0]}\nWho has it: {top['owner']}.\n"
              f"Upgrades: {result['gate']['verdict']}.{others}\n\nWe will write again after the next step.\n")
    return {"vendor": vendor, "customer": update}
