"""The words that go to the customer, the carrier and the change record. Every number comes from the measures."""
from .sim import CLIENT, SERVER, Case


def report(case: Case, r: dict) -> dict:
    m, cause = r["measures"], r["cause"]
    spans = ", ".join(f"{s}-{s + 5} s" for s in r["loss_seconds"][:8])
    who = case.carrier
    if cause == "path_loss":
        return {
            "verdict": f"The path between the two sites drops packets ({who})",
            "why": f"{m['lost_down']} of {m['sent']} packets left the data center and never reached the office ({m['loss_pct']}%), in bursts. Full-size and small packets are both lost.",
            "owner": who,
            "customer": f"Your freezes are real. In the two minutes we recorded, {m['loss_pct']}% of the screen data was lost between our data center and your office, in short bursts. We are raising it with {who} and moving your traffic to the second carrier while they look.",
            "carrier": "\n".join([f"Packet loss on your circuit, traffic {SERVER} to {CLIENT}.",
                                  f"Lost: {m['lost_down']} of {m['sent']} packets, seen leaving our edge and not arriving.",
                                  f"Bursts at: {spans} after the capture start.",
                                  "Examples (IP ID / TCP seq): " + "; ".join(f"{e['ip_id']} / {e['seq']}" for e in r["examples"][:4]),
                                  "Both captures attached. Please check the interfaces on this path for errors and drops."]),
            "change": "route-map PREFER-B permit 10\n set local-preference 200\n!\nrouter bgp 64512\n neighbor 198.51.100.9 route-map PREFER-B in\n!\n! apply: clear ip bgp 198.51.100.9 soft in",
            "rollback": "router bgp 64512\n no neighbor 198.51.100.9 route-map PREFER-B in\n!\n! apply: clear ip bgp 198.51.100.9 soft in",
            "note": "This steers outbound traffic only. The return direction needs AS-path prepending or the carrier's community.",
            "check": "Capture at both ends again for two minutes: lost packets must be 0.",
        }
    if cause == "packet_size":
        return {
            "verdict": "Full-size packets do not fit through the tunnel",
            "why": f"All {m['big_lost']} packets over 1400 bytes were lost and no smaller packet was. Ping uses small packets, so it looks fine.",
            "owner": "Our network team",
            "customer": "Your files and windows hang because large packets do not fit through the encrypted tunnel to your office. We are lowering the packet size on the tunnel; no change is needed on your computers.",
            "carrier": "No carrier ticket: the pattern follows packet size, not time or circuit.",
            "change": "interface Tunnel10\n ip mtu 1400\n ip tcp adjust-mss 1360",
            "rollback": "interface Tunnel10\n no ip mtu\n no ip tcp adjust-mss",
            "note": "Open sessions keep their old size; only new TCP connections pick up the smaller one.",
            "check": "Open a new session: a 1360-byte segment must cross, and nothing over 1400 bytes may be sent.",
        }
    if cause == "queue":
        return {
            "verdict": "Packets wait in a queue: the link is full, not broken",
            "why": f"Nothing is lost, but the one-way time rises from {m['transit_ms']} ms to {m['worst_transit_ms']} ms from second {r['slow_seconds'][0]}.",
            "owner": "Our network team",
            "customer": "Your line is not dropping data. It fills up, and your screen updates wait behind other traffic. We are giving the desktop session priority on that link.",
            "carrier": "No carrier ticket: nothing is lost. Check utilization on our own uplink first.",
            "change": "class-map match-all DESKTOP\n match access-group name RDP\npolicy-map WAN-OUT\n class DESKTOP\n  priority percent 30\n class class-default\n  fair-queue\ninterface GigabitEthernet0/0\n service-policy output WAN-OUT",
            "rollback": "interface GigabitEthernet0/0\n no service-policy output WAN-OUT\nno policy-map WAN-OUT\nno class-map DESKTOP",
            "note": "The access list RDP (TCP and UDP 3389) must exist. Priority helps only if this router is where the queue builds; a shaper may be needed below the carrier's rate.",
            "check": "Capture during the same busy minute: the one-way time must stay under 50 ms.",
        }
    if cause == "server":
        return {
            "verdict": "Not the network: the server answers late",
            "why": f"No packet is lost and the one-way time stays near {m['transit_ms']} ms, but the server takes {m['server_ms']:.0f} ms (median) to start a reply after the request reaches it.",
            "owner": "Server team",
            "customer": "We checked the path to your office and it is clean. The delay is on the server that runs your desktop, and our server team has it now.",
            "carrier": "No carrier ticket.",
            "change": "No network change. Hand to the server team with both captures: check CPU ready time, memory pressure and disk latency on the session host.",
            "rollback": "Nothing to roll back.",
            "note": "The captures show when the reply starts, not why it is late.",
            "check": "Median reply time under 100 ms in a new capture.",
        }
    if cause == "healthy":
        return {
            "verdict": "Healthy: nothing to change",
            "why": f"{m['sent']} packets sent, 0 lost, one-way time {m['transit_ms']} ms, server reply {m['server_ms']:.0f} ms.",
            "owner": "Nobody",
            "customer": "We checked your connection after the maintenance window: no lost data and normal response times.",
            "carrier": "No carrier ticket.",
            "change": "No change.",
            "rollback": "Nothing to roll back.",
            "note": "Two minutes of traffic cannot rule out a fault that comes and goes.",
            "check": "Keep the captures as the baseline for this site.",
        }
    return {
        "verdict": "These captures do not settle it",
        "why": f"{m['lost_down']} packets lost toward the office and {m['lost_up']} toward the server: too few for one cause.",
        "owner": "Senior engineer on call",
        "customer": "We have not found the cause yet and are recording a longer sample.",
        "carrier": "No carrier ticket yet.",
        "change": "No change until the cause is known.",
        "rollback": "Nothing to roll back.",
        "note": "Capture longer, and add a third point between the two.",
        "check": "Repeat with at least ten minutes of traffic.",
    }
