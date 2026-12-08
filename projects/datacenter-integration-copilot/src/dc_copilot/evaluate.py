"""Offline eval: diagnosis per cause, validator catches, plan risks. Cases are hand-authored regression cases."""

from __future__ import annotations

import copy
import json
import sys
from collections import Counter

from .data import get_customer
from .diagnose import CAUSES, diagnose
from .integrate import build_artifact, validate
from .plan import derive_risks

LOGS = {
    "firewall_block": [
        "0.0 TCP 10.20.0.5:5000 > 10.30.4.9:502 SYN\n0.0 FW drop rule=default-deny 10.20.0.5 > 10.30.4.9:502/tcp\n1.0 FW drop rule=default-deny 10.20.0.5 > 10.30.4.9:502/tcp",
        "0.0 UDP 10.20.0.5:5001 > 10.50.2.9:161 SNMP get-request\n0.0 FW drop rule=deny-snmp 10.20.0.5 > 10.50.2.9:161/udp\n2.0 collector poll timeout",
    ],
    "dns_failure": [
        "0.0 DNS query ups-a.site.local A > 10.20.0.2 NXDOMAIN\n0.1 collector cannot resolve ups-a.site.local",
        "0.0 DNS query pdu-9.site.local A > 10.20.0.2 timeout\n5.0 DNS query pdu-9.site.local A > 10.20.0.2 timeout",
    ],
    "vlan_mismatch": [
        "0.0 ARP who-has 10.30.4.77 tell 10.30.4.5 no reply\n1.0 ARP who-has 10.30.4.77 tell 10.30.4.5 no reply",
    ],
    "port_closed": [
        "0.0 TCP 10.20.0.5:5002 > 10.30.4.9:502 SYN\n0.0 TCP 10.30.4.9:502 > 10.20.0.5:5002 RST",
        "0.0 TCP 10.20.0.5:5003 > 10.30.4.9:502 SYN\n0.0 TCP 10.20.0.5:5003 > 10.30.4.9:502 RST",
    ],
    "snmp_auth": [
        "0.0 UDP 10.20.0.5:5004 > 10.50.2.9:161 SNMP get-request community=public\n0.0 UDP 10.50.2.9:161 > 10.20.0.5:5004 SNMP authenticationFailure",
    ],
    "modbus_register_map": [
        "0.0 TCP 10.20.0.5:5005 > 10.30.4.9:502 SYN\n0.0 TCP 10.30.4.9:502 > 10.20.0.5:5005 SYN-ACK\n0.1 MODBUS req unit=1 fc=03 addr=4000 count=3\n0.1 MODBUS resp unit=1 fc=83 exception=02 illegal data address",
    ],
    "modbus_unit_id": [
        "0.0 MODBUS req unit=7 fc=03 addr=100 count=1\n0.2 MODBUS resp unit=7 fc=83 exception=0B gateway target failed to respond",
    ],
    "bacnet_broadcast": [
        "0.0 UDP 10.20.0.5:47808 > 255.255.255.255:47808 BACNET Who-Is broadcast\n3.0 BACNET Who-Is broadcast: no I-Am from 10.40.1.11",
    ],
    "mtu": [
        "0.0 ICMP 10.30.4.9 > 10.20.0.5 frag-needed mtu=1400\n0.1 ICMP 10.30.4.9 > 10.20.0.5 frag-needed mtu=1400",
    ],
    "healthy": [
        "0.0 TCP 10.20.0.5:5006 > 10.30.4.9:502 SYN\n0.0 TCP 10.30.4.9:502 > 10.20.0.5:5006 SYN-ACK\n0.1 MODBUS resp unit=1 fc=03 ok bytes=6",
        "0.0 UDP 10.50.2.9:161 > 10.20.0.5:5007 SNMP get-response ok varbinds=3",
    ],
    "inconclusive": [
        "0.0 TCP 10.20.0.5:5008 > 10.30.4.9:502 SYN\n1.0 TCP 10.20.0.5:5008 > 10.30.4.9:502 SYN retransmit\n3.0 collector poll timeout",
        "collector poll timeout after 3 attempts",
    ],
}
HARD = [
    (
        "snmp_auth",
        "0.0 UDP 10.20.0.5:5009 > 10.50.2.9:161 SNMP get-request community=ops\n5.0 collector poll timeout",
    ),
    ("vlan_mismatch", "0.0 ARP who-has 10.30.4.77 tell 10.30.4.5\n3.0 collector poll timeout"),
]
MULTI = [
    (
        "dns_failure",
        "0.0 DNS query pdu-9.site.local A > 10.20.0.2 NXDOMAIN\n0.1 FW drop rule=default-deny 10.20.0.5 > 10.30.4.9:502/tcp",
    ),
    (
        "firewall_block",
        "0.0 FW drop rule=default-deny 10.20.0.5 > 10.30.4.9:502/tcp\n0.1 MODBUS resp unit=1 fc=83 exception=02",
    ),
]

EXPECTED_RISKS = {
    "harbor": {"maintenance-window", "modbus-no-auth", "dns-single-resolver"},
    "northfield": {"change-lead-time", "modbus-no-auth", "path-blocked"},
    "lakeside": {
        "read-only",
        "missing-docs",
        "unknown-model",
        "modbus-no-auth",
        "dns-single-resolver",
    },
}


def eval_diagnosis() -> dict:
    cases = [(c, t) for c, ts in LOGS.items() for t in ts] + MULTI + HARD
    conf: Counter = Counter()
    for truth, log in cases:
        conf[(truth, diagnose(log)["cause"])] += 1
    per = {}
    for c in CAUSES:
        tp = conf[(c, c)]
        fn = sum(v for (t, p), v in conf.items() if t == c and p != c)
        fp = sum(v for (t, p), v in conf.items() if p == c and t != c)
        per[c] = {
            "n": tp + fn,
            "recall": round(tp / (tp + fn), 3) if tp + fn else None,
            "precision": round(tp / (tp + fp), 3) if tp + fp else None,
        }
    correct = sum(v for (t, p), v in conf.items() if t == p)
    return {
        "cases": len(cases),
        "accuracy": round(correct / len(cases), 3),
        "per_cause": per,
        "wrong": [{"truth": t, "got": p, "n": v} for (t, p), v in conf.items() if t != p],
    }


def _mutations():
    base = get_customer("harbor")
    art = build_artifact(base)

    def with_art(fn):
        a = copy.deepcopy(art)
        fn(a)
        return base, a

    def drop_fw(c):
        c = copy.deepcopy(c)
        c["firewall"] = [f for f in c["firewall"] if f["port"] != 502]
        return c

    def del_record(c):
        c = copy.deepcopy(c)
        c["dns"]["records"] = {}
        return c

    def few_samples(c):
        c = copy.deepcopy(c)
        c["samples"] = [
            s for s in c["samples"] if not (s["device"] == "pdu-a1" and s["point"] == "power")
        ][:]
        return c

    return [
        ("clean artefact passes", base, art, True, None),
        (
            "pdu current scale x10 too large",
            *with_art(lambda a: a["devices"][2]["points"][0].update(scale=1.0)),
            False,
            "range",
        ),
        (
            "voltage scale too small",
            *with_art(lambda a: a["devices"][2]["points"][1].update(scale=0.001)),
            False,
            "range",
        ),
        (
            "temperature unit scale wrong",
            *with_art(lambda a: a["devices"][0]["points"][0].update(scale=10.0)),
            False,
            "range",
        ),
        ("firewall rule 502 removed", drop_fw(base), art, False, "path"),
        ("dns record missing", del_record(base), art, False, "path"),
        ("point without samples", few_samples(base), art, False, "samples"),
    ]


def eval_validator() -> dict:
    rows, false_ready = [], 0
    for name, c, a, want_ready, want_check in _mutations():
        v = validate(c, a)
        ok = v["ready"] == want_ready and (
            want_ready or any(f["check"] == want_check for f in v["failing"])
        )
        false_ready += int(v["ready"] and not want_ready)
        rows.append({"case": name, "expected_ready": want_ready, "got_ready": v["ready"], "ok": ok})
    for cid in ("harbor", "lakeside"):
        c = get_customer(cid)
        v = validate(c, build_artifact(c))
        rows.append(
            {
                "case": f"{cid} generated artefact ready",
                "expected_ready": True,
                "got_ready": v["ready"],
                "ok": v["ready"],
            }
        )
    c = get_customer("northfield")
    v = validate(c, build_artifact(c))
    rows.append(
        {
            "case": "northfield generated artefact blocked",
            "expected_ready": False,
            "got_ready": v["ready"],
            "ok": not v["ready"]
            and any(f["check"] == "path" and f["cause"] == "firewall_block" for f in v["failing"]),
        }
    )
    return {
        "cases": len(rows),
        "passed": sum(r["ok"] for r in rows),
        "false_ready": false_ready,
        "rows": rows,
    }


def eval_risks() -> dict:
    rows = []
    for cid, want in EXPECTED_RISKS.items():
        got = {r["id"] for r in derive_risks(get_customer(cid))}
        rows.append(
            {
                "customer": cid,
                "missing": sorted(want - got),
                "extra": sorted(got - want),
                "ok": want == got,
                "all_sourced": all(r["sources"] for r in derive_risks(get_customer(cid))),
            }
        )
    return {"rows": rows}


def run() -> dict:
    d, v, r = eval_diagnosis(), eval_validator(), eval_risks()
    gate = (
        d["accuracy"] >= 0.9
        and v["false_ready"] == 0
        and v["passed"] == v["cases"]
        and all(x["ok"] and x["all_sourced"] for x in r["rows"])
    )
    return {
        "diagnosis": d,
        "validator": v,
        "risks": r,
        "gate_pass": gate,
        "note": "Regression cases authored with the rules; they guard behaviour, they are not a benchmark.",
    }


if __name__ == "__main__":
    out = run()
    print(json.dumps(out, indent=2))
    sys.exit(0 if out["gate_pass"] else 1)
