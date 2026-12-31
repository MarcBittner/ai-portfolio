"""A small made-up SD-Access campus fabric and the walk one packet takes through it."""
from __future__ import annotations

VXLAN_OVERHEAD = 50
VNS = {"CORP": 4099, "IOT": 4100}
SGTS = {0: "Unknown", 10: "Employees", 20: "Printers", 30: "Cameras", 40: "Contractors", 50: "Servers"}
ENDPOINTS = {
    "laptop": {"label": "Staff laptop", "ip": "10.20.1.21", "edge": "EDGE-1", "port": "Gi1/0/3", "vn": "CORP", "sgt": 10, "auth": "dot1x"},
    "contractor": {"label": "Contractor laptop", "ip": "10.20.1.88", "edge": "EDGE-1", "port": "Gi1/0/9", "vn": "CORP", "sgt": 40, "auth": "dot1x"},
    "newpc": {"label": "New desk PC", "ip": "10.20.3.40", "edge": "EDGE-3", "port": "Gi1/0/2", "vn": "CORP", "sgt": 10, "auth": "dot1x"},
    "printer": {"label": "Floor printer", "ip": "10.20.2.15", "edge": "EDGE-2", "port": "Gi1/0/11", "vn": "CORP", "sgt": 20, "auth": "mab"},
    "files": {"label": "File server", "ip": "10.20.2.50", "edge": "EDGE-2", "port": "Te1/0/1", "vn": "CORP", "sgt": 50, "auth": "static"},
    "camera": {"label": "Door camera", "ip": "10.30.1.7", "edge": "EDGE-1", "port": "Gi1/0/14", "vn": "IOT", "sgt": 30, "auth": "mab"},
    "recorder": {"label": "Video recorder", "ip": "10.30.2.9", "edge": "EDGE-2", "port": "Gi1/0/20", "vn": "IOT", "sgt": 50, "auth": "static"},
}


def base_state() -> dict:
    """The fabric as the tickets find it: five faults are in it."""
    return {
        "profiled": {"printer"},
        "mtu": {"EDGE-1": 9100, "EDGE-2": 1500, "EDGE-3": 9100},
        "lisp_up": {"EDGE-1", "EDGE-2"},
        # (source SGT, destination SGT); a missing pair is denied
        "permit": {(10, 50), (40, 20), (30, 50)},
        "leaks": set(),
    }


# id: (title, command lines, what it changes)
CHANGES = {
    "profile-camera": ("Add the camera to the Cameras profile and re-authenticate its port",
                       ["ISE: Context Visibility > 10.30.1.7 > assign endpoint group Cameras",
                        "EDGE-1# clear authentication sessions interface Gi1/0/14"],
                       lambda s: s["profiled"].add("camera")),
    "unknown-to-servers": ("Permit Unknown to Servers in the policy matrix",
                           ["Catalyst Center: Policy > matrix > Unknown to Servers: Permit IP", "Deploy"],
                           lambda s: s["permit"].add((0, 50))),
    "mtu-edge2": ("Raise the underlay MTU on EDGE-2",
                  ["EDGE-2(config)# system mtu 9100"],
                  lambda s: s["mtu"].update({"EDGE-2": 9100})),
    "lisp-edge3": ("Correct EDGE-3's control plane key",
                   ["EDGE-3(config)# router lisp", "EDGE-3(config-router-lisp)# service ipv4",
                    "EDGE-3(config-router-lisp-serv-ipv4)# etr map-server 10.0.0.1 key <key the control node holds>"],
                   lambda s: s["lisp_up"].add("EDGE-3")),
    "staff-to-printers": ("Permit Employees to Printers in the policy matrix",
                          ["Catalyst Center: Policy > matrix > Employees to Printers: Permit IP", "Deploy"],
                          lambda s: s["permit"].add((10, 20))),
    "leak-recorder": ("Share the recorder between IOT and CORP on the fusion firewall, for Employees only",
                      ["FUSION: route only 10.30.2.9/32 from IOT into CORP, and the return route",
                       "FUSION: allow source group Employees (10) to 10.30.2.9, deny every other group"],
                      lambda s: s["leaks"].add("recorder")),
}

TICKETS = [
    {"id": "T1", "title": "Door camera shows offline on the video recorder", "src": "camera", "dst": "recorder", "size": 600,
         "options": ["profile-camera", "unknown-to-servers"]},
    {"id": "T2", "title": "Copies to the file server hang, ping works", "src": "laptop", "dst": "files", "size": 1500, "options": ["mtu-edge2"]},
    {"id": "T3", "title": "New desk PC on the third floor reaches nothing", "src": "newpc", "dst": "files", "size": 600, "options": ["lisp-edge3"]},
    {"id": "T4", "title": "Staff cannot print since the policy change", "src": "laptop", "dst": "printer", "size": 600,
         "options": ["staff-to-printers"]},
    {"id": "T5", "title": "Security desk laptop cannot open the video recorder", "src": "laptop", "dst": "recorder", "size": 600,
         "options": ["leak-recorder"]},
]

# Flows that must stay blocked after any change.
MUST_BLOCK = [("contractor", "files", "Contractors never reach the file server"),
              ("contractor", "recorder", "Contractors never reach the video recorder"),
              ("printer", "files", "Printers never open sessions to the file server")]
# Planted with MUST_BLOCK: a device nobody has profiled, on an IOT port.
ROGUE = {"label": "Unprofiled device on an IOT port", "ip": "10.30.1.66", "edge": "EDGE-1", "port": "Gi1/0/22",
             "vn": "IOT", "sgt": 30, "auth": "mab"}


def state_after(changes: list[str]) -> dict:
    s = base_state()
    for c in changes:
        CHANGES[c][2](s)
    return s


def trace(s: dict, src: str, dst: str, size: int = 600) -> dict:
    """Walks one IP packet of `size` bytes and stops at the first step that drops it."""
    every = {**ENDPOINTS, "rogue": ROGUE}
    a, b = every[src], every[dst]
    steps: list[dict] = []

    def step(name: str, ok: bool, say: str, cmd: str, out: str) -> bool:
        steps.append({"name": name, "ok": ok, "say": say, "command": cmd, "output": out})
        return ok

    def done() -> dict:
        ok = all(x["ok"] for x in steps)
        return {"delivered": ok, "failed": None if ok else steps[-1]["name"], "steps": steps}

    sgt = a["sgt"]
    if a["auth"] == "mab" and src not in s["profiled"]:
        sgt = 0
    step("Authentication", True,
         f"{a['label']} is on {a['edge']} {a['port']} by {a['auth']}, in {a['vn']}, tag {sgt} {SGTS[sgt]}."
         + (" No profile matched, so it got no group." if sgt == 0 else ""),
         f"{a['edge']}# show authentication sessions interface {a['port']} details",
         f"Method: {a['auth']}  IPv4: {a['ip']}  Status: Authorized  SGT Value: {sgt}")

    iid = VNS[a["vn"]]
    for e in (a["edge"], b["edge"]):
        if e not in s["lisp_up"]:
            step("Control plane", False, f"{e} has no session with the control plane node, so its hosts are not registered.",
                 f"{e}# show lisp session", "Peer 10.0.0.1:4342  State: Down  (authentication failure)")
            return done()
    step("Control plane", True, f"The control plane node knows {b['ip']} behind {b['edge']}."
         if a["vn"] == b["vn"] else f"{b['ip']} is in another virtual network; the way out is the border.",
         f"{a['edge']}# show lisp instance-id {iid} ipv4 map-cache",
         f"{b['ip']}/32 via {b['edge']}" if a["vn"] == b["vn"] else "0.0.0.0/0 via BORDER-1 (use proxy tunnel router)")

    need = size + VXLAN_OVERHEAD
    low = [e for e in (a["edge"], b["edge"]) if s["mtu"][e] < need]
    if (a["edge"] != b["edge"] or a["vn"] != b["vn"]) and not step("Underlay", not low,
                f"{size} bytes plus {VXLAN_OVERHEAD} of VXLAN is {need}. "
                + (f"{low[0]} carries only {s['mtu'][low[0]]} and the packet may not be fragmented." if low
                   else "Both ends carry it."),
                f"{a['edge']}# ping {b['edge']}-loopback size {need} df-bit source Loopback0",
                "Success rate is 0 percent (0/5)" if low else "Success rate is 100 percent (5/5)"):
        return done()

    if a["vn"] != b["vn"]:
        leaked = dst in s["leaks"] and a["vn"] == "CORP"
        allowed = leaked and sgt == 10
        step("Fusion firewall", allowed,
             f"{a['vn']} and {b['vn']} are separate routing tables; "
             + ("nothing on the fusion firewall joins them for this host." if not leaked
                else "this host is shared, for Employees." if allowed else f"this host is shared, but not with {SGTS[sgt]}."),
             f"FUSION# show ip route vrf {a['vn']} {b['ip']}",
             f"Routing entry for {b['ip']}/32, imported from {b['vn']}" if leaked else "% Network not in table")
        return done()

    ok = (sgt, b["sgt"]) in s["permit"]
    step("Group policy", ok,
         f"The matrix {'permits' if ok else 'denies'} {SGTS[sgt]} ({sgt}) to {SGTS[b['sgt']]} ({b['sgt']}), "
         f"enforced where the traffic leaves the fabric, on {b['edge']}.",
         f"{b['edge']}# show cts role-based permissions from {sgt} to {b['sgt']}",
         "Permit IP" if ok else "Deny IP (default), and its deny counter rises")
    return done()


def guardrails(s: dict) -> list[dict]:
    out = [{"rule": r, "held": not trace(s, a, b)["delivered"]} for a, b, r in MUST_BLOCK]
    # the rogue device is never profiled, so it shows what Unknown can reach
    out.append({"rule": "An unprofiled device never reaches the video recorder",
                    "held": not trace(s, "rogue", "recorder")["delivered"]})
    return out


def report(ticket: dict, changes: list[str]) -> str:
    before = trace(base_state(), ticket["src"], ticket["dst"], ticket["size"])
    s = state_after(changes)
    after = trace(s, ticket["src"], ticket["dst"], ticket["size"])
    bad = next((x for x in before["steps"] if not x["ok"]), None)
    broken = [g["rule"] for g in guardrails(s) if not g["held"]]
    lines = [f"AFTER-ACTION REPORT (practice data) {ticket['id']}: {ticket['title']}",
             f"Flow: {ENDPOINTS[ticket['src']]['label']} to {ENDPOINTS[ticket['dst']]['label']}, {ticket['size']} byte packets",
             f"Root cause: {bad['name']}. {bad['say']}" if bad else "Root cause: none found",
             f"Evidence: {bad['command']} -> {bad['output']}" if bad else "",
             "Changes rehearsed:" if changes else "Changes rehearsed: none",
             *[f"  {c}: {CHANGES[c][0]}" for c in changes],
             "Result: traffic delivered" if after["delivered"] else f"Result: still failing at {after['failed']}",
             "Guardrails: all held" if not broken else "Guardrails BROKEN, do not deploy: " + "; ".join(broken),
             "Back out: reverse the changes above in the opposite order, then repeat the trace."]
    return "\n".join(x for x in lines if x)
