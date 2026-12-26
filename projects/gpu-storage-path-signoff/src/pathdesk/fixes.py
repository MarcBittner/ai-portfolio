"""Turns the open findings into files a partner can apply: an Ansible playbook, a SONiC patch, a kubelet setting."""
import json

import yaml

from .parse import lossless_target, switch_port


class Readable(yaml.SafeDumper):
    pass


Readable.add_representer(str, lambda d, s: d.represent_scalar("tag:yaml.org,2002:str", s, style="|" if "\n" in s else None))

UNIT = "/etc/systemd/system/{}.service"


def unit(what, commands):
    runs = "\n".join(f"ExecStart={c}" for c in commands)
    return (f"[Unit]\nDescription={what}\nAfter=systemd-modules-load.service network-online.target\n"
            f"Wants=network-online.target\nBefore=kubelet.service\n\n"
            f"[Service]\nType=oneshot\nRemainAfterExit=yes\n{runs}\n\n[Install]\nWantedBy=multi-user.target\n")


def at_boot(name, what, commands):
    return [{"name": f"{what} at every boot", "ansible.builtin.copy": {
                "dest": UNIT.format(name), "mode": "0644", "content": unit(what, commands)}},
            {"name": f"Start {name} now and at boot", "ansible.builtin.systemd_service": {
                "name": f"{name}.service", "enabled": True, "state": "restarted", "daemon_reload": True}}]


def host_playbook(node, ids):
    cap, tasks = node.cap, []
    if "gds" in ids:
        mods = ["nvidia_fs"] + (["nvidia_peermem"] if node.design.storage.transport == "userspace-rdma" else [])
        tasks.append({"name": "Load the GPUDirect modules at every boot", "ansible.builtin.copy": {
            "dest": "/etc/modules-load.d/gpudirect.conf", "mode": "0644", "content": "\n".join(mods) + "\n"}})
        tasks += [{"name": f"Load {m} now", "ansible.builtin.command": f"modprobe {m}", "changed_when": False} for m in mods]
    if "iommu" in ids:
        tasks.append({"name": "Turn the IOMMU off from the next boot (bare metal only)",
                      "ansible.builtin.command": 'grubby --update-kernel=ALL --args="intel_iommu=off amd_iommu=off"',
                      "changed_when": True})
    if "acs" in ids:
        tasks += at_boot("gpu-acs-off", "Clear ACS on the switch ports between GPU and NIC",
                         [f"/usr/sbin/setpci -s {bdf} ECAP_ACS+0x6.w=0000" for bdf in node.redirecting_ports()])
    pause = []
    for n, nic in cap.nics.items():
        if not nic.netdev:
            continue
        if f"mtu:{n}" in ids:
            tasks.append({"name": f"Raise the MTU of {nic.netdev}", "ansible.builtin.shell":
                          f'nmcli connection modify "$(nmcli -g GENERAL.CONNECTION device show {nic.netdev})" '
                          f"802-3-ethernet.mtu 9000 && nmcli device reapply {nic.netdev}", "changed_when": True})
        if f"pfc-host:{n}" in ids:
            dscp, prio = lossless_target(cap, node.design.leaf_ports.get(n))
            mask = ",".join("1" if i == prio else "0" for i in range(8))
            pause += [f"/usr/bin/mlnx_qos -i {nic.netdev} --trust dscp --pfc {mask}",
                      f"/bin/sh -c 'echo {dscp << 2} > /sys/class/infiniband/{n}/tc/1/traffic_class'"]
    if pause:
        tasks += at_boot("rdma-lossless", "Pause storage traffic instead of dropping it", pause)
    if not tasks:
        return None
    play = [{"name": "Host fixes for the GPU storage path", "hosts": "gpu_nodes", "become": True, "tasks": tasks}]
    return ("# For RHEL 9 with NetworkManager. Read it, then run it on one drained lab node first.\n"
            + yaml.dump(play, Dumper=Readable, sort_keys=False, width=1000))


def escape(name):
    return name.replace("~", "~0").replace("/", "~1")


def switch_patch(node, ids):
    """RFC 6902, for `config apply-patch`. Classes that already pause stay as they are."""
    cap, ops, mapped = node.cap, [], set()
    for n, nic in cap.nics.items():
        port = node.design.leaf_ports.get(n)
        if f"pfc-switch:{n}" not in ids or not port or not cap.switch:
            continue
        if f"pfc-host:{n}" in node.ids or not nic.qos:
            dscp, prio = lossless_target(cap, port)
        else:
            dscp = nic.tclass >> 2
            prio = nic.qos.dscp_prio[dscp]
        entry = cap.switch["PORT_QOS_MAP"].get(port)
        if not isinstance(entry, dict):
            ops.append({"op": "add", "path": f"/PORT_QOS_MAP/{port}",
                        "value": {"dscp_to_tc_map": "AZURE", "pfc_enable": str(prio)}})
            continue
        tc, paused, _ = switch_port(cap, port, dscp)
        name = str(entry.get("dscp_to_tc_map", "")).strip("[]").split("|")[-1]
        if tc != prio and isinstance(cap.switch["DSCP_TO_TC_MAP"].get(name), dict) and (name, dscp) not in mapped:
            mapped.add((name, dscp))
            there = str(dscp) in cap.switch["DSCP_TO_TC_MAP"][name]
            ops.append({"op": "replace" if there else "add", "path": f"/DSCP_TO_TC_MAP/{escape(name)}/{dscp}",
                        "value": str(prio)})
        if prio not in paused:
            ops.append({"op": "replace" if "pfc_enable" in entry else "add", "path": f"/PORT_QOS_MAP/{port}/pfc_enable",
                        "value": ",".join(map(str, sorted(paused | {prio})))})
    return json.dumps(ops, indent=2) + "\n" if ops else None


def kubelet(ids):
    if "topology-policy" not in ids:
        return None
    return ("# Merge into the kubelet configuration of the GPU nodes, drain the node, remove\n"
            "# /var/lib/kubelet/cpu_manager_state, then restart the kubelet.\n"
            "apiVersion: kubelet.config.k8s.io/v1beta1\nkind: KubeletConfiguration\n"
            "cpuManagerPolicy: static\nreservedSystemCPUs: \"0,1\"   # adjust to your node\n"
            "topologyManagerPolicy: restricted\n")


def files(node, ids):
    made = {"host": host_playbook(node, ids), "switch": switch_patch(node, ids), "kubelet": kubelet(ids)}
    return {k: v for k, v in made.items() if v}
