"""Fictional fabric runbook. Each section is one retrievable unit; `actions` are what the section recommends
(mutating ones need operator approval; titles are filled from the incident)."""
from __future__ import annotations

DOCS = {
    "FAB-GEN": "Fabric operations: measurement and triage",
    "FAB-OPT": "Optics and receive power",
    "FAB-FLAP": "Carrier flaps",
    "FAB-ECMP": "Congestion and ECMP balance",
    "FAB-FW": "Switch firmware rollout",
    "FAB-CABLE": "Cabling and NetBox reconciliation",
    "FAB-MAINT": "Maintenance windows",
}


def _a(kind: str, title: str, mutating: bool) -> dict:
    return {"kind": kind, "title": title, "mutating": mutating}


SECTIONS: list[dict] = [
    {"doc": "FAB-GEN", "sec": "2.1", "title": "How fabric reliability is measured",
     "text": "Fabric goodput SLI is one minus lost GPU-hours divided by the GPU-hours available to the training job. "
             "Lost GPU-hours counts every minute a job runs below full speed because of the network, times every GPU "
             "in the job, because one slow link slows all ranks. The SLO is 99.5 percent per job window and the "
             "error budget is the remaining 0.5 percent. Report budget burn and the projected GPU-hours lost per day.",
     "actions": []},
    {"doc": "FAB-GEN", "sec": "3.1", "title": "Error counter limits",
     "text": "Frame errors (CRC) must stay below 10 per million frames; healthy links run under 1. RoCE traffic "
             "tolerates almost no loss: 100 errors per million costs about 10 percent of job speed in the cost model. "
             "Administrative link-down during an approved window is not a flap.",
     "actions": []},
    {"doc": "FAB-GEN", "sec": "4.1", "title": "Triage order",
     "text": "Check in this order: approved maintenance windows, recent change events and firmware, cabling "
             "reconciliation against NetBox, then per-link optics, flaps and congestion. When no hypothesis fits "
             "the evidence, escalate to the network on-call engineer and propose no automatic action.",
     "actions": []},
    {"doc": "FAB-OPT", "sec": "3.1", "title": "Optical receive power limit",
     "text": "Optical receive power on a 400G link must stay above -6.0 dBm; healthy optics read about -2 dBm. "
             "A link below the limit is at risk of frame errors and flaps.",
     "actions": []},
    {"doc": "FAB-OPT", "sec": "4.1", "title": "Receive power falling with rising frame errors",
     "text": "Receive power falling steadily while frame errors rise on the same link, with traffic unchanged and no "
             "recent change, is a degrading optic or a dirty connector. The other uplink of the leaf stays healthy. "
             "Read the optic diagnostics at both ends, drain the link so traffic moves to the sibling uplink, then "
             "clean the connector or replace the optic through a field ticket.",
     "actions": [_a("collect_dom", "Read optic diagnostics (DOM) at both ends of {link}", False),
                 _a("drain_link", "Drain {link} so traffic moves to the sibling uplink", True),
                 _a("open_ticket", "Open a field ticket to clean or replace the optic on {link}", True)]},
    {"doc": "FAB-FLAP", "sec": "3.1", "title": "Carrier flap limit",
     "text": "A carrier flap is a link going down and up. More than three flaps in an hour on one link is a fault. "
             "Each flap stalls collective communication for every job running over the link.",
     "actions": []},
    {"doc": "FAB-FLAP", "sec": "4.1", "title": "Recurring flaps on a node link",
     "text": "Recurring carrier flaps on a node link, with error bursts only at the flap minutes, optics otherwise "
             "stable and no recent change, point to the cable, the connector seat or the node NIC. Shut the port to "
             "stop the stalls so the scheduler removes the node from the job, then replace the cable or move the "
             "node to a spare port through a field ticket.",
     "actions": [_a("collect_dom", "Read link-down reasons and optic diagnostics for {link}", False),
                 _a("drain_link", "Shut {link} and let the scheduler remove the node from the job", True),
                 _a("open_ticket", "Open a field ticket to replace the cable on {link}", True)]},
    {"doc": "FAB-ECMP", "sec": "3.1", "title": "Uplink utilisation limit",
     "text": "Uplink utilisation above 85 percent for more than five minutes is saturated.",
     "actions": []},
    {"doc": "FAB-ECMP", "sec": "3.2", "title": "PFC pause limit",
     "text": "PFC pause frames above 500 per second on a link mean the receiving side is congested and is slowing "
             "its senders.",
     "actions": []},
    {"doc": "FAB-ECMP", "sec": "4.1", "title": "One uplink saturated while the sibling uplink is idle",
     "text": "Utilisation rising on one uplink while the other uplink of the same leaf falls by a similar amount, "
             "with no frame errors and healthy optics, is hash polarisation: an unbalanced ECMP spread. It often "
             "starts when a new job begins with a different traffic pattern. Show the per-path load, then change the "
             "ECMP hash seed on that leaf in a rolling change.",
     "actions": [_a("show_hash", "Show the per-path load and hash inputs on {leaf}", False),
                 _a("change_hash_seed", "Change the ECMP hash seed on {leaf} (one leaf, rolling)", True)]},
    {"doc": "FAB-ECMP", "sec": "4.2", "title": "Both uplinks busy",
     "text": "Both uplinks of a leaf rising together mean added demand or a topology change, not hashing. Compare "
             "the NetBox reconciliation before changing any hash setting.",
     "actions": []},
    {"doc": "FAB-FW", "sec": "4.1", "title": "Errors on every port of one switch after a firmware push",
     "text": "Frame errors stepping up on all ports of one leaf within minutes of a firmware push, while other "
             "leaves are clean and optics are normal, is a firmware regression. The running version differs from "
             "the target recorded in NetBox. Compare per-port errors before and after, roll the switch back to the "
             "target version and pause the next rollout wave.",
     "actions": [_a("compare_ports", "Compare per-port error rates before and after the push on {leaf}", False),
                 _a("rollback_fw", "Roll {leaf} back to firmware {target}", True),
                 _a("pause_rollout", "Pause the next rollout wave until {leaf} is verified", True)]},
    {"doc": "FAB-FW", "sec": "4.2", "title": "Rollout verification policy",
     "text": "A rollout wave is verified when error counters on the upgraded switches stay at their baseline for "
             "30 minutes. A failed verification stops the pipeline before the next wave.",
     "actions": []},
    {"doc": "FAB-CABLE", "sec": "4.1", "title": "Node found at a different port than NetBox",
     "text": "LLDP shows a node attached to a different switch port than the NetBox cable record, often after a "
             "cabling work order, while the links are error free. Traffic that was local to a leaf now crosses the "
             "spine, so both uplinks of the leaf rise together. Confirm the neighbour with LLDP, then either move the "
             "node back to its declared port or, if the move was intended, correct the NetBox record.",
     "actions": [_a("show_lldp", "Show the LLDP neighbours for {node}", False),
                 _a("open_ticket", "Open a re-cabling ticket: move {node} back to {declared}", True),
                 _a("update_netbox", "Update the NetBox cable to the observed port {observed} if the move was intended", True)]},
    {"doc": "FAB-CABLE", "sec": "4.2", "title": "NetBox record changes",
     "text": "Every NetBox cable change needs a work order reference and a second reader. Reconciliation runs "
             "again after each change.",
     "actions": []},
    {"doc": "FAB-MAINT", "sec": "4.1", "title": "Alarms inside an approved maintenance window",
     "text": "Light loss or a drained link on a cable that NetBox marks as under maintenance, inside the approved "
             "window, is expected. The sibling uplink absorbs the traffic and the job loses nothing. Take no action "
             "and confirm the link returns when the window closes.",
     "actions": [_a("verify_restore", "Check that {link} is back up when the window closes", False)]},
    {"doc": "FAB-MAINT", "sec": "4.2", "title": "Window overrun",
     "text": "If the link is still down after the window closes, page the on-call engineer.",
     "actions": []},
]
for _s in SECTIONS:
    _s["id"] = f"{_s['doc']}/{_s['sec']}"
BY_ID = {s["id"]: s for s in SECTIONS}
