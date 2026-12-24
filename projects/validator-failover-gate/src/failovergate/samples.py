"""Five invented incidents as raw artefacts, and what each step would change in them."""
import base64
import copy
import hashlib
import json
import math
from datetime import timedelta

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

from . import snp
from .evidence import BAD, read_host, read_kube, read_lease, read_metrics, stamp, when

# Derived from a fixed phrase, so evidence a browser holds still matches after a restart. It protects nothing.
CHIP = ec.derive_private_key(int.from_bytes(hashlib.sha256(b"invented chip").digest()), ec.SECP384R1())
IMAGE = hashlib.sha384(b"signer image 2.8.1").digest()
STANDBY_KEY = hashlib.sha256(b"standby transport key").hexdigest()
NONCE = hashlib.sha256(b"release request").hexdigest()
TCB = {"bootloader": 4, "tee": 0, "snp": 23, "microcode": 219}
GOOD_REPORT = {"measurement": IMAGE, "tcb": TCB, "nonce": NONCE, "public_key": STANDBY_KEY}

INCIDENTS = {
    "cut-off": {"title": "Cut off, may still be signing", "validator": "validator-03", "now": "2026-03-12T03:14:30Z",
                "tip": 4120877, "last_signed": 4120754, "block": 2, "power": 140, "missing": 140, "missed": 214,
                "host": ("running", "impaired"), "lease": ("2026-03-12T03:14:12Z", "open", "signer")},
    "grant-revoked": {"title": "Key grant revoked, host still up", "validator": "validator-07", "now": "2026-04-02T14:51:20Z",
                      "tip": 5033410, "last_signed": 5033240, "block": 2, "power": 110, "missing": 110, "missed": 171,
                      "host": ("running", "ok"), "lease": ("2026-04-02T14:41:00Z", "closed", "key-service")},
    "halted": {"title": "Chain halted, needs this vote", "validator": "validator-11", "now": "2026-05-07T21:44:10Z",
               "tip": 9310441, "last_signed": 9310441, "block": 3, "power": 140, "missing": 210, "missed": 12, "quiet": 262,
               "precommit": 0.65, "host": ("stopped", "not-applicable"), "lease": None},
    "host-gone": {"title": "Host terminated, standby ready", "validator": "validator-02", "now": "2026-03-19T09:02:05Z",
                  "tip": 4377029, "last_signed": 4376960, "block": 2, "power": 90, "missing": 90, "missed": 70,
                  "host": ("terminated", "not-applicable"), "lease": None},
    "old-firmware": {"title": "Host terminated, standby firmware old", "validator": "validator-05", "now": "2026-04-22T18:30:45Z",
                     "tip": 5790112, "last_signed": 5790021, "block": 2, "power": 120, "missing": 120, "missed": 97,
                     "host": ("terminated", "not-applicable"), "lease": None, "microcode": 209},
}


def dump(doc) -> str:
    return json.dumps(doc, indent=2)


def hexlines(raw: bytes) -> str:
    h = raw.hex()
    return "\n".join(h[i:i + 64] for i in range(0, len(h), 64))


def address(validator: str) -> str:
    return hashlib.sha256(validator.encode()).hexdigest()[:40].upper()


def instance_id(validator: str) -> str:
    return "i-0" + hashlib.sha256(validator.encode()).hexdigest()[40:56]


def status_node(height: int, at: str) -> dict:
    return {"node_info": {"network": "lantern-1", "version": "0.38.12"},
            "sync_info": {"latest_block_height": str(height), "latest_block_time": at, "catching_up": False}}


def metrics_text(s: dict, height: int, block: float) -> str:
    c, a = 'chain_id="lantern-1"', address(s["validator"])
    p = "cometbft_consensus_"
    pre = s.get("precommit", 1 - s["missing"] / 1000)
    return "\n".join([
        f"# TYPE {p}height gauge", f"{p}height{{{c}}} {height}",
        f"# TYPE {p}validators_power gauge", f"{p}validators_power{{{c}}} 1000",
        f"# TYPE {p}missing_validators_power gauge", f"{p}missing_validators_power{{{c}}} {s['missing']}",
        f"# TYPE {p}validator_power gauge", f'{p}validator_power{{{c},validator_address="{a}"}} {s["power"]}',
        f"# TYPE {p}validator_last_signed_height gauge",
        f'{p}validator_last_signed_height{{{c},validator_address="{a}"}} {s["last_signed"]}',
        f"# TYPE {p}round_voting_power_percent gauge",
        f'{p}round_voting_power_percent{{{c},vote_type="prevote"}} {round(pre + (s["power"] / 1000 if "precommit" in s else 0), 4):g}',
        f'{p}round_voting_power_percent{{{c},vote_type="precommit"}} {pre:g}',
        f"# TYPE {p}block_interval_seconds histogram",
        f"{p}block_interval_seconds_sum{{{c}}} {height * block}", f"{p}block_interval_seconds_count{{{c}}} {height}"]) + "\n"


def incident(key: str) -> dict:
    s = INCIDENTS[key]
    v, now, inst = s["validator"], s["now"], instance_id(s["validator"])
    state, system = s["host"]
    last_block = stamp(when(now) - timedelta(seconds=s.get("quiet", 1)))
    pod = {"items": [
        {"kind": "Node", "metadata": {"name": f"tee-{v[-2:]}"}, "spec": {"providerID": f"aws:///us-east-1b/{inst}"},
         "status": {"conditions": [{"type": "Ready", "status": "Unknown", "reason": "NodeStatusUnknown",
                                    "message": "Kubelet stopped posting node status."}]}},
        {"kind": "Pod", "metadata": {"name": f"{v}-signer-a-0", "namespace": "validators",
                                     "deletionTimestamp": stamp(when(now) - timedelta(seconds=95))},
         "spec": {"nodeName": f"tee-{v[-2:]}"}, "status": {"phase": "Running"}}]}
    host = {"InstanceStatuses": [{"InstanceId": inst, "InstanceState": {"Name": state}, "SystemStatus": {"Status": system},
                                  "InstanceStatus": {"Status": system}}]}
    lease = ""
    if s["lease"]:
        renewed, renewals, by = s["lease"]
        lease = dump({"key": v, "holder": inst, "renewed_at": renewed, "ttl_seconds": 300, "renewals": renewals, "enforced_by": by})
    chain = {"chain_id": "lantern-1",
             "slashing_params": {"signed_blocks_window": "10000", "min_signed_per_window": "0.500000000000000000",
                                 "downtime_jail_duration": "600s", "slash_fraction_double_sign": "0.050000000000000000",
                                 "slash_fraction_downtime": "0.000100000000000000"},
             "signing_info": {"address": address(v), "start_height": "1", "jailed_until": "1970-01-01T00:00:00Z",
                              "tombstoned": False, "missed_blocks_counter": str(s["missed"])},
             "validator": {"moniker": v, "tokens": "4200000"}}
    pem = CHIP.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    policy = {"allowed_images": {"signer 2.8.1": IMAGE.hex()}, "minimum_tcb": TCB, "nonce": NONCE, "chip_public_key": pem,
              "max_clock_skew_seconds": 10, "sentry_url": "http://sentry-a.lantern.internal:26657",
              "standby": {"statefulset": f"{v}-signer-b", "public_key": STANDBY_KEY}}
    report = snp.build_report(CHIP, **GOOD_REPORT | {"tcb": TCB | {"microcode": s.get("microcode", TCB["microcode"])}})
    texts = {"kube": dump(pod), "host": dump(host), "lease": lease,
             "status": dump({k: status_node(s["tip"], last_block) for k in ("sentry-a", "sentry-b", "standby")}),
             "metrics": metrics_text(s, s["tip"], s["block"]), "chain": dump(chain), "old_state": "",
             "report": hexlines(report), "policy": dump(policy)}
    return {"case": key, "validator": v, "now": now, "artefacts": {k: {"captured_at": now, "text": t} for k, t in texts.items()}}


def old_disk_state(key: str) -> str:
    s = INCIDENTS[key]
    vote = f"2|{s['tip'] + 1}|0|{hashlib.sha256(key.encode()).hexdigest()}|lantern-1".encode()
    return dump({"height": str(s["tip"] + 1), "round": 0, "step": 2, "signature": base64.b64encode(hashlib.sha512(vote).digest()).decode(),
                 "signbytes": vote.hex().upper()})


def replace(bundle: dict, name: str, change) -> None:
    doc = json.loads(bundle["artefacts"][name]["text"])
    change(doc)
    bundle["artefacts"][name]["text"] = dump(doc)


def key_host(b: dict) -> str:
    return read_kube(b["artefacts"]["kube"]["text"])["instance"]


def pass_time(b: dict, seconds: int) -> None:
    """The evidence as it would read later, if nobody does anything else."""
    now = when(b["now"]) + timedelta(seconds=seconds)
    b["now"] = stamp(now)
    art = b["artefacts"]
    host = read_host(art["host"]["text"])[key_host(b)] if art["host"]["text"] else {"state": "", "system": ""}
    settled = host["state"] in ("stopped", "terminated")
    if host["state"] == "stopping" and host["system"] != "impaired":
        replace(b, "host", lambda d: next(i for i in d["InstanceStatuses"] if i["InstanceId"] == key_host(b)).update(
            InstanceState={"Name": "stopped"}, SystemStatus={"Status": "not-applicable"}, InstanceStatus={"Status": "not-applicable"}))
    if art["lease"]["text"] and not settled:
        x = read_lease(art["lease"]["text"])
        if x["open"] and x["in_signer"]:
            replace(b, "lease", lambda d: d.update(renewed_at=stamp(max(x["renewed"], now - timedelta(seconds=18)))))
    m = read_metrics(art["metrics"]["text"])
    blocks = 0

    def grow(d):
        nonlocal blocks
        latest = max(when(n["sync_info"]["latest_block_time"]) for n in d.values())
        # A chain that was already silent stays silent.
        if (when(art["status"]["captured_at"]) - latest).total_seconds() <= max(30, 10 * m["block_s"]):
            blocks = math.floor((now - latest).total_seconds() / m["block_s"] + 1e-9)
        for n in d.values():
            i = n["sync_info"]
            i["latest_block_height"] = str(int(i["latest_block_height"]) + blocks)
            i["latest_block_time"] = stamp(when(i["latest_block_time"]) + timedelta(seconds=blocks * m["block_s"]))
    replace(b, "status", grow)

    def miss(d):
        d["signing_info"]["missed_blocks_counter"] = str(min(int(d["signing_info"]["missed_blocks_counter"]) + blocks,
                                                             int(d["slashing_params"]["signed_blocks_window"])))
    replace(b, "chain", miss)
    for k, a in art.items():
        # A machine that is off and a copied file do not change, so they keep the time they were first read.
        if not (k == "old_state" or (k == "host" and settled)):
            a["captured_at"] = b["now"]


def act(bundle: dict, action: str) -> dict:
    """Returns a changed copy. ValueError when the step does not fit the evidence."""
    from .gate import decide
    b = copy.deepcopy(bundle)
    art = b["artefacts"]
    try:
        if action == "minute":
            pass_time(b, 60)
        elif action == "jump":
            d = decide(b)
            if d["verdict"] != "wait" and not (d["safe_at"] and not d["fenced_at"]):
                raise ValueError("there is no fixed end to go to")
            pass_time(b, int((when(d["safe_at"]) - when(b["now"])).total_seconds()))
        elif action == "close_renewals":
            replace(b, "lease", lambda d: d.update(renewals="closed"))
            art["lease"]["captured_at"] = b["now"]
        elif action == "stop_host":
            def stop(d):
                inst = next(i for i in d["InstanceStatuses"] if i["InstanceId"] == key_host(b))
                if inst["InstanceState"]["Name"] not in ("running", "pending"):
                    raise ValueError("the host is not running")
                inst["InstanceState"] = {"Name": "stopping"}
            replace(b, "host", stop)
            art["host"]["captured_at"] = b["now"]
        elif action == "read_disk":
            if b.get("case") != "halted":
                raise ValueError("only the sample has a disk to read; paste the file from yours")
            art["old_state"] = {"captured_at": b["now"], "text": old_disk_state("halted")}
        elif action == "other_standby":
            if b.get("case") not in INCIDENTS:
                raise ValueError("only the samples have a second standby; paste its report")
            art["report"] = {"captured_at": b["now"], "text": incident(b["case"])["artefacts"]["report"]["text"]
                             if not INCIDENTS[b["case"]].get("microcode") else hexlines(snp.build_report(CHIP, **GOOD_REPORT))}
        else:
            raise ValueError("unknown step")
    except BAD as e:
        raise ValueError(f"This step does not fit the evidence: {e}") from None
    return b
