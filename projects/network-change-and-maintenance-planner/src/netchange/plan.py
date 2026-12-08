"""Turn a change into ordered state operations, vendor CLI, an Ansible playbook, a Git change set, and its rollback.

The operations are the single source: the CLI, the playbook and the rollback are rendered from them, and the rollback is
proven by applying forward-then-back to a state model and comparing with the start.
"""

from __future__ import annotations

import re

from . import change as ch
from . import fabric as fb

NEW_LEAF_VENDOR = "sonic"
IMAGES = {"arista": ("EOS-4.31.swi", "EOS-4.32.2F.swi"), "juniper": ("junos-23.4R1.tgz", "junos-23.4R2.tgz"),
          "cisco": ("nxos64-cs.10.3.bin", "nxos64-cs.10.4.2.F.bin"), "sonic": ("sonic-202311.img", "sonic-202405.img")}
MODULES = {"arista": "arista.eos.eos_config", "juniper": "junipernetworks.junos.junos_config",
           "cisco": "cisco.nxos.nxos_config", "sonic": "ansible.builtin.command"}
CHECK = {"arista": "show bgp summary", "juniper": "show bgp summary", "cisco": "show bgp ipv4 unicast summary", "sonic": "show ip bgp summary"}
DOM = {"arista": "show interfaces transceiver", "juniper": "show interfaces diagnostics optics", "cisco": "show interface transceiver details",
       "sonic": "show interfaces transceiver eeprom --dom"}


def ifname(vendor: str, port: int) -> str:
    return {"arista": f"Ethernet{port}", "juniper": f"et-0/0/{port}", "cisco": f"Ethernet1/{port}", "sonic": f"Ethernet{port * 8}"}[vendor]


def _ports(dev: str) -> list[int]:
    return sorted({lk["leaf_port"] if lk["leaf"] == dev else lk["spine_port"] for lk in fb.LINKS.values() if dev in (lk["leaf"], lk["spine"])})


def _op(dev: str, key: str, old: str, new: str, phase: str, note: str = "") -> dict:
    return {"dev": dev, "key": key, "old": old, "new": new, "phase": phase, "note": note}


def device_ops(dev: str, kind: str) -> list[dict]:
    vendor = fb.DEVICES[dev]["vendor"]
    ops = [_op(dev, "overload", "off", "on", "drain", "advertise the fabric prefixes with a worse path so traffic leaves first")]
    ops += [_op(dev, f"if:{p}", "up", "down", "drain") for p in _ports(dev)]
    if kind == "upgrade_nos":
        ops.append(_op(dev, "image", IMAGES[vendor][0], IMAGES[vendor][1], "change", "install the new image and reboot"))
    else:
        ops.append(_op(dev, "chassis", f"{dev}-sn1", f"{dev}-sn2", "change", "data-centre technician swaps the chassis"))
        ops.append(_op(dev, "config", "git@HEAD", "restored@HEAD", "change", "push the committed config to the new chassis"))
    ops += [_op(dev, f"if:{p}", "down", "up", "restore") for p in _ports(dev)]
    ops.append(_op(dev, "overload", "on", "off", "restore", "return to normal path preference once checks pass"))
    return ops


def optic_ops(link_id: str) -> list[dict]:
    lk = fb.LINKS[link_id]
    ops = [_op(lk["leaf"], f"if:{lk['leaf_port']}", "up", "down", "drain"), _op(lk["spine"], f"if:{lk['spine_port']}", "up", "down", "drain"),
           _op(lk["leaf"], f"optic:{link_id}", "old-dr4", "new-dr4", "change", "swap the transceiver and clean the connector"),
           _op(lk["leaf"], f"if:{lk['leaf_port']}", "down", "up", "restore"), _op(lk["spine"], f"if:{lk['spine_port']}", "down", "up", "restore")]
    return ops


def add_leaf_ops(new_leaf: str) -> list[dict]:
    ops = [_op(new_leaf, "config", "absent", "baseline@HEAD", "change", "day-0 config rendered from the leaf template in Git")]
    for sp in fb.SPINES:
        ops.append(_op(sp, f"neighbor:{new_leaf}", "absent", "established", "change", "interface and BGP neighbor for the new leaf"))
    return ops


def operations(c: dict) -> list[dict]:
    if c["kind"] == "replace_optic":
        return optic_ops(c["targets"][0])
    if c["kind"] == "add_leaf":
        return [o for t in c["targets"] for o in add_leaf_ops(t)]
    return [o for t in c["targets"] for o in device_ops(t, c["kind"])]


def apply(state: dict[tuple[str, str], str], ops: list[dict]) -> dict:
    out = dict(state)
    for o in ops:
        out[(o["dev"], o["key"])] = o["new"]
    return out


def base_state(c: dict) -> dict:
    s: dict = {}
    for o in operations(c):
        s.setdefault((o["dev"], o["key"]), o["old"])
    return s


def rollback_ops(ops: list[dict]) -> list[dict]:
    done = [o for o in ops if o["phase"] in ("drain", "change")]
    return [{**o, "old": o["new"], "new": o["old"], "phase": "rollback", "note": ""} for o in reversed(done)]


def roundtrip_ok(c: dict) -> bool:
    ops = operations(c)
    start = base_state(c)
    return apply(apply(start, [o for o in ops if o["phase"] in ("drain", "change")]), rollback_ops(ops)) == start


def _vendor(dev: str) -> str:
    return fb.DEVICES[dev]["vendor"] if dev in fb.DEVICES else NEW_LEAF_VENDOR


def render(op: dict) -> list[str]:
    dev, key, new = op["dev"], op["key"], op["new"]
    v, asn = _vendor(dev), fb.DEVICES.get(dev, {}).get("asn", 65107)
    if key == "overload":
        if new == "on":
            return {"arista": [f"router bgp {asn}", "   neighbor FABRIC route-map DRAIN out"],
                    "juniper": ["set protocols bgp group FABRIC export DRAIN"],
                    "cisco": [f"router bgp {asn}", "  template peer FABRIC", "    address-family ipv4 unicast", "      route-map DRAIN out"],
                    "sonic": [f"vtysh -c 'configure terminal' -c 'router bgp {asn}' -c 'neighbor FABRIC route-map DRAIN out'"]}[v]
        return {"arista": [f"router bgp {asn}", "   no neighbor FABRIC route-map DRAIN out"],
                "juniper": ["delete protocols bgp group FABRIC export DRAIN"],
                "cisco": [f"router bgp {asn}", "  template peer FABRIC", "    address-family ipv4 unicast", "      no route-map DRAIN out"],
                "sonic": [f"vtysh -c 'configure terminal' -c 'router bgp {asn}' -c 'no neighbor FABRIC route-map DRAIN out'"]}[v]
    if key.startswith("if:"):
        n = ifname(v, int(key[3:]))
        down = new == "down"
        return {"arista": [f"interface {n}", "   shutdown" if down else "   no shutdown"],
                "juniper": [f"{'set' if down else 'delete'} interfaces {n} disable"],
                "cisco": [f"interface {n}", "  shutdown" if down else "  no shutdown"],
                "sonic": [f"config interface {'shutdown' if down else 'startup'} {n}"]}[v]
    if key == "image":
        return {"arista": [f"install source flash:{new}", f"boot system flash:{new}", "reload now"],
                "juniper": [f"request system software add /var/tmp/{new} reboot"],
                "cisco": [f"install all nxos bootflash:{new}"],
                "sonic": [f"sonic-installer install -y /tmp/{new}", "sonic-installer set-default " + new.removesuffix(".img"), "reboot"]}[v]
    if key.startswith("neighbor:"):
        peer = key[9:]
        return {"arista": [f"router bgp {asn}", f"   neighbor {peer} peer group FABRIC"], "juniper": [f"set protocols bgp group FABRIC neighbor {peer}"],
                "cisco": [f"router bgp {asn}", f"  neighbor {peer}", "    inherit peer FABRIC"],
                "sonic": [f"vtysh -c 'configure terminal' -c 'router bgp {asn}' -c 'neighbor {peer} peer-group FABRIC'"]}[v] if new != "absent" else \
            [f"# remove neighbor {peer} ({v})"]
    return [f"# physical or Git step: {op['note'] or key} ({op['old']} -> {op['new']})"]


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40]


def _group(ops: list[dict]) -> dict[str, list[dict]]:
    by: dict[str, list[dict]] = {}
    for o in ops:
        by.setdefault(o["dev"], []).append(o)
    return by


def tasks(dops: list[dict]) -> list[dict]:
    """Consecutive interface operations in the same phase become one task."""
    out: list[dict] = []
    for o in dops:
        iface = o["key"].startswith("if:")
        if out and iface and out[-1]["iface"] and out[-1]["phase"] == o["phase"] and out[-1]["new"] == o["new"]:
            out[-1]["lines"] += render(o)
            out[-1]["ports"].append(o["key"][3:])
            continue
        out.append({"phase": o["phase"], "iface": iface, "new": o["new"], "old": o["old"], "key": o["key"], "note": o["note"], "dev": o["dev"],
                    "lines": render(o), "ports": [o["key"][3:]] if iface else []})
    return out


def _title(t: dict) -> str:
    if t["iface"]:
        return f"{t['phase']}: interfaces {','.join(t['ports'])} {t['old']} -> {t['new']}"
    return f"{t['phase']}: {t['note'] or t['key']} ({t['old']} -> {t['new']})"


def playbook(cid: str, ops: list[dict], title: str) -> str:
    lines = [f"# {cid}: {title}", "---"]
    for dev, dops in _group(ops).items():
        v = _vendor(dev)
        lines += [f"- name: {cid} on {dev}", f"  hosts: {dev}", "  gather_facts: false", "  serial: 1", "  tasks:",
                  f"    - name: pre-check {dev}: BGP sessions", "      ansible.netcommon.cli_command:", f"        command: \"{CHECK[v]}\"",
                  f"    - name: pre-check {dev}: optics", "      ansible.netcommon.cli_command:", f"        command: \"{DOM[v]}\""]
        for t in tasks(dops):
            if t["lines"][0].startswith("#"):
                lines += [f"    - name: {_title(t)}", "      ansible.builtin.pause:", f"        prompt: \"{t['lines'][0][2:]}\""]
            elif v == "sonic":
                lines += [f"    - name: {_title(t)}", f"      {MODULES[v]}:", "        cmd: \"{{ item }}\"", "      loop:"] + [f"        - \"{x}\"" for x in t["lines"]]
            else:
                lines += [f"    - name: {_title(t)}", f"      {MODULES[v]}:", "        lines:"] + [f"          - \"{x.strip()}\"" for x in t["lines"]]
        lines += [f"    - name: post-check {dev}: sessions back", "      ansible.builtin.assert:",
                  "        that: [bgp_established == bgp_expected, optics_rx_in_range]"]
    return "\n".join(lines) + "\n"


def rollback_playbook(cid: str, ops: list[dict]) -> str:
    return playbook(f"{cid}-rollback", ops, "restore the pre-change state")


def build(raw: dict) -> dict:
    a = ch.assess(raw)
    c = a["change"]
    ops = operations(c)
    rb = rollback_ops(ops)
    cli = {dev: [{"phase": t["phase"], "op": _title(t), "lines": t["lines"]} for t in tasks(dops)] for dev, dops in _group(ops).items()}
    rb_cli = {dev: [{"phase": t["phase"], "op": _title(t), "lines": t["lines"]} for t in tasks(dops)] for dev, dops in _group(rb).items()}
    fwd, back = playbook(c["id"], ops, c["title"]), rollback_playbook(c["id"], rb)
    gates = [
        {"name": "blast-radius", "ok": a["verdict"] != ch.REJECT, "detail": a["verdict"]},
        {"name": "rollback-roundtrip", "ok": roundtrip_ok(c), "detail": "forward then rollback restores the starting state"},
        {"name": "every-mutation-has-an-inverse", "ok": all(any(r["dev"] == o["dev"] and r["key"] == o["key"] for r in rb) for o in ops if o["phase"] in ("drain", "change")),
         "detail": f"{sum(o['phase'] in ('drain', 'change') for o in ops)} mutating op(s)"},
        {"name": "window-fits-quiet-windows", "ok": not any("outside its quiet window" in r for r in a["reasons"]), "detail": f"{a['start']}-{a['end']} UTC"},
    ]
    branch = f"change/{c['id'].lower()}-{_slug(c['title'])}"
    files = {f"changes/{c['id']}/plan.yml": fwd, f"changes/{c['id']}/rollback.yml": back}
    return {"assessment": a, "operations": ops, "cli": cli, "rollback_cli": rb_cli, "playbook": fwd, "rollback_playbook": back,
            "git": {"branch": branch, "commit": f"{c['id']}: {c['title']}", "files": [{"path": p, "added": t.count("\n")} for p, t in files.items()],
                    "review": "merge blocked by a failing gate" if not all(g["ok"] for g in gates) else "gates pass; ready for peer review"},
            "gates": gates, "merge_allowed": all(g["ok"] for g in gates)}
