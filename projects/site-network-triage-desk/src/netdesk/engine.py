"""Path checks and SOP audit, computed from site configuration. Each failed check carries the change that clears it."""

import ipaddress

from .sites import VLANS, seed

INSIDE = {"wms", "print-server", "hq-apps"}


def _serial(site, device):
    return f"Q2XX-{site}-{device}".upper()


def _switch_port(site, s, port, label, mode, value):
    """The same switch change, written for the gear the site runs."""
    if s["gear"] == "Meraki":
        body = f'"allowedVlans": "{value}"' if mode == "trunk" else f'"vlan": {value}'
        return f"PUT /api/v1/devices/{_serial(site, 'sw1')}/switch/ports/{port}\n{{ {body} }}"
    what = f"Tagged VLANs: {value}" if mode == "trunk" else f"Native VLAN: {value}"
    return f"UniFi Network > {site}-sw1 > Port Manager > {label}\n{what}"


def _fix(fid, title, change, rollback):
    return {"id": fid, "title": title, "change": change, "rollback": rollback}


def policy_for(s, vlan, dest, port):
    for p in s["policies"]:
        hit = p["dst"] == dest or (p["dst"] == "inside" and dest in INSIDE)
        if vlan in p["src"] and hit and (port in p["ports"] or p["ports"] == [0]):
            return p
    return None


def trace(state, site, client, dest, port):
    """Walk from the device to the service. Checks after the first failure are not run."""
    s = state["sites"][site]
    kind, name = client.split(":", 1)
    checks = []

    def add(step, ok, detail, fix=None):
        checks.append({"step": step, "ok": ok, "detail": detail, "fix": None if ok else fix})
        return ok

    def result():
        failed = next((c for c in checks if not c["ok"]), None)
        return {"checks": checks, "ok": failed is None, "cause": failed["detail"] if failed else None,
                "fix": failed["fix"] if failed else None}

    if kind == "vpn":
        u = state["users"][name]
        if not add("Account", u["enabled"], f"{name} is {'enabled' if u['enabled'] else 'disabled'}"):
            return result()
        in_group = "remote-access" in u["groups"]
        if not add("Access group", in_group, f"{name} is {'in' if in_group else 'not in'} the remote-access group",
                   _fix(f"group:{name}", f"Add {name} to remote-access",
                        f"Directory: add {name} to group remote-access\nReason: VPN access is granted by group, never per user",
                        f"Directory: remove {name} from group remote-access")):
            return result()
        add("Second factor", u["mfa"], f"MFA is {'enrolled' if u['mfa'] else 'not enrolled'}")
        add("Name lookup", dest in state["dns"], f"{dest} resolves through the VPN resolver")
        return result()

    if kind == "ssid":
        vlan = s["ssids"][name]
        add("Wi-Fi", True, f"SSID {name} is broadcast and tags VLAN {vlan} ({VLANS[vlan]})")
    else:
        vlan = s["access_ports"][name]
        want = 40 if name == "label-printer" else vlan
        if not add("Switch port", vlan == want, f"Port for {name} is on VLAN {vlan} ({VLANS[vlan]})"
                   + ("" if vlan == want else f", the printer VLAN is {want}"),
                   _fix(f"port:{site}:{name}", f"Move the {name} port to VLAN {want}",
                        _switch_port(site, s, 12, name, "access", want), _switch_port(site, s, 12, name, "access", vlan))):
            return result()

    allowed = ",".join(map(str, s["uplink_vlans"]))
    carried = vlan in s["uplink_vlans"]
    if not add("Uplink trunk", carried, f"Uplink carries VLANs {allowed}" + ("" if carried else f"; VLAN {vlan} is missing"),
               _fix(f"trunk:{site}:{vlan}", f"Allow VLAN {vlan} on the uplink",
                    _switch_port(site, s, 48, "Uplink", "trunk", ",".join(map(str, sorted(s["uplink_vlans"] + [vlan])))),
                    _switch_port(site, s, 48, "Uplink", "trunk", allowed))):
        return result()

    d = s["dhcp"][vlan]
    free = d["size"] - d["used"]
    if not add("DHCP", free > 0, f"Scope {s['nets'][vlan]}: {d['used']} of {d['size']} leases used, lease {d['lease_hours']} h",
               _fix(f"dhcp:{site}:{vlan}", "Widen the scope and shorten the lease",
                    f"config system dhcp server\n  edit {vlan}\n    set lease-time 43200\n    config ip-range\n      edit 1\n"
                    f"        set end-ip {s['nets'][vlan].rsplit('.', 1)[0]}.220\n      next\n    end\n  next\nend",
                    f"Restore lease-time {d['lease_hours'] * 3600} and the previous end-ip ({d['size']} addresses)")):
        return result()

    if not add("DNS", dest in state["dns"], f"{dest} resolves through {d['dns']}"):
        return result()
    target = state["dns"][dest]

    p = policy_for(s, vlan, target, port)
    ok = bool(p) and p["action"] == "accept"
    detail = (f"Policy {p['id']} {p['name']} {'accepts' if p['action'] == 'accept' else 'denies'} {VLANS[vlan]} to {target}:{port}" if p
              else f"No firewall policy lets {VLANS[vlan]} reach {target}:{port}; the implicit deny drops it")
    if not add("Firewall", ok, detail,
               _fix(f"policy:{site}:{vlan}:{target}:{port}", f"Allow {VLANS[vlan]} to {target} on TCP {port} only",
                    f'config firewall policy\n  edit 0\n    set name "{VLANS[vlan].lower()}-to-{target}"\n'
                    f'    set srcintf "vlan{vlan}"\n    set dstintf "hq-tunnel"\n    set srcaddr "{site}-{VLANS[vlan]}"\n'
                    f'    set dstaddr "{target}"\n    set service "TCP-{port}"\n    set action accept\n'
                    f'    set schedule "always"\n    set logtraffic all\n  next\nend',
                    "Delete the new policy by the id FortiOS assigned to it")):
        return result()

    net = s["nets"][vlan]
    selected = any(ipaddress.ip_network(net).subnet_of(ipaddress.ip_network(x)) for x in s["tunnel"]["selectors"])
    add("VPN to HQ", s["tunnel"]["up"] and selected,
        f"Tunnel is {'up' if s['tunnel']['up'] else 'down'}; {net} is {'' if selected else 'not '}in its selectors",
        _fix(f"selector:{site}:{vlan}", f"Add {net} to the tunnel selectors",
             f'config vpn ipsec phase2-interface\n  edit "hq-{VLANS[vlan].lower()}"\n    set phase1name "hq-tunnel"\n'
             f"    set src-subnet {ipaddress.ip_network(net).network_address} 255.255.255.0\n  next\nend\n"
             f"Add the matching return selector and route on the HQ side",
             f'config vpn ipsec phase2-interface\n  delete "hq-{VLANS[vlan].lower()}"\nend'))
    return result()


def audit(state):
    """The site standard, checked on each site."""
    out = []
    for sid, s in state["sites"].items():
        def rule(code, text, ok, evidence, fix=None, sid=sid):
            out.append({"site": sid, "code": code, "rule": text, "ok": ok, "evidence": evidence, "fix": None if ok else fix})

        open_guest = next((p for p in s["policies"] if 90 in p["src"] and p["dst"] == "inside" and p["action"] == "accept"), None)
        rule("SOP-1", "Guest Wi-Fi cannot reach inside systems", not open_guest,
             f"Policy {open_guest['id']} {open_guest['name']} accepts Guest to inside" if open_guest else "Guest to inside is denied",
             open_guest and _fix(f"guest:{sid}", f"Remove policy {open_guest['name']}",
                                 f"config firewall policy\n  delete {open_guest['id']}\nend",
                                 f"Re-create policy {open_guest['id']} {open_guest['name']} from the last backup"))
        m = s["management"]
        rule("SOP-2", "No Telnet; SNMP community is not a default", not m["telnet"] and m["snmp_community"] not in ("public", "private"),
             f"Telnet {'on' if m['telnet'] else 'off'}, SNMP community {'is a default' if m['snmp_community'] == 'public' else 'is set'}",
             _fix(f"mgmt:{sid}", "Turn Telnet off and replace the SNMP community",
                  f"UniFi Network > {sid} > Settings > Device SSH and SNMP\nTelnet: off\nSNMP community: (from the vault)",
                  "Restore the previous management settings from the controller backup"))
        rule("SOP-3", "Firmware is on the current release", s["firmware"] == "current", f"Firmware is {s['firmware']}",
             _fix(f"firmware:{sid}", "Schedule the upgrade for the next maintenance window",
                  f"{s['gear']}: schedule firmware upgrade, {sid}, Sunday 02:00 site time",
                  f"{s['gear']}: roll back to the previous firmware"))
    return out


def apply(state, fid):
    kind, *a = fid.split(":")
    if kind == "group":
        state["users"][a[0]]["groups"].append("remote-access")
        return
    s = state["sites"][a[0]]
    if kind == "trunk":
        s["uplink_vlans"] = sorted(s["uplink_vlans"] + [int(a[1])])
    elif kind == "port":
        s["access_ports"][a[1]] = 40
    elif kind == "dhcp":
        s["dhcp"][int(a[1])].update(size=200, lease_hours=12)
    elif kind == "policy":
        s["policies"].insert(0, {"id": 100 + len(s["policies"]), "name": f"allow-{a[2]}", "src": [int(a[1])], "dst": a[2],
                                 "ports": [int(a[3])], "action": "accept"})
    elif kind == "selector":
        s["tunnel"]["selectors"].append(s["nets"][int(a[1])])
    elif kind == "guest":
        s["policies"] = [p for p in s["policies"] if not (90 in p["src"] and p["dst"] == "inside" and p["action"] == "accept")]
    elif kind == "mgmt":
        s["management"].update(telnet=False, snmp_community="rotated")
    elif kind == "firmware":
        s["firmware"] = "current"


def available(state, tickets):
    """Changes the current configuration calls for."""
    found = [trace(state, t["site"], t["client"], t["dest"], t["port"])["fix"] for t in tickets]
    found += [r["fix"] for r in audit(state)]
    return {f["id"]: f for f in found if f}


def replay(applied, tickets):
    """Rebuild the network from the seed plus approved changes. A change nothing calls for is refused."""
    state = seed()
    for fid in applied:
        if fid not in available(state, tickets):
            raise ValueError(f"change {fid!r} is not proposed for the current configuration")
        apply(state, fid)
    return state
