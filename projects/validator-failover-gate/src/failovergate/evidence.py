"""Reads the pasted artefacts. Anything unreadable becomes a problem on that artefact, never a guess."""
import json
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

from . import snp

NAMES = {
    "kube": "kubectl get node,pod -o json",
    "host": "aws ec2 describe-instance-status --include-all-instances",
    "lease": "Signer lease record",
    "status": "/status of two sentries and the standby",
    "metrics": "Sentry /metrics",
    "chain": "Slashing params and signing info",
    "old_state": "Old host's priv_validator_state.json",
    "report": "Standby's SEV-SNP attestation report (hex)",
    "policy": "Key release policy",
}
BAD = (KeyError, TypeError, ValueError, AttributeError, IndexError, OverflowError, RecursionError, StopIteration)
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")


def when(text: str) -> datetime:
    try:
        t = datetime.fromisoformat(text)
    except ValueError:
        raise ValueError(f"time {text[:40]} is not written like 2026-03-12T03:14:30Z") from None
    if t.tzinfo is None:
        raise ValueError(f"time {text} has no zone")
    if not 1970 <= t.year <= 2200:
        raise ValueError(f"time {text} is out of range")
    return t.astimezone(UTC)


def stamp(t: datetime) -> str:
    return t.replace(microsecond=0, tzinfo=None).isoformat() + "Z"


def number(value, low, high, what: str) -> float:
    if isinstance(value, bool):
        raise TypeError(f"{what} is not a number")
    n = float(value)
    if not low <= n <= high:
        raise ValueError(f"{what} {value} is outside {low} to {high:g}")
    return n


def name(value, what: str) -> str:
    if not isinstance(value, str) or not NAME.fullmatch(value):
        raise ValueError(f"{what} is not a plain name")
    return value


def flag(value, what: str) -> bool:
    if not isinstance(value, bool):
        raise TypeError(f"{what} must be true or false")
    return value


def read_kube(text: str) -> dict:
    items = json.loads(text)["items"]
    pods = [i for i in items if i["kind"] == "Pod"]
    nodes = {i["metadata"]["name"]: i for i in items if i["kind"] == "Node"}
    if len(pods) != 1:
        raise ValueError(f"expected the one pod that held the key, found {len(pods)}")
    pod = pods[0]
    node = nodes[pod["spec"]["nodeName"]]
    ready = {c["type"]: c["status"] for c in node["status"]["conditions"]}["Ready"]
    return {"pod": name(pod["metadata"]["name"], "pod name"), "node": name(node["metadata"]["name"], "node name"),
            "namespace": name(pod["metadata"]["namespace"], "namespace"),
            "deleting": bool(pod["metadata"].get("deletionTimestamp")), "phase": str(pod["status"]["phase"]),
            "ready": ready, "instance": node["spec"]["providerID"].rsplit("/", 1)[1]}


def read_host(text: str) -> dict:
    out = {}
    for i in json.loads(text)["InstanceStatuses"]:
        out[name(i["InstanceId"], "instance id")] = {
            "state": str(i["InstanceState"]["Name"]), "system": str(i["SystemStatus"]["Status"])}
    if not out:
        raise ValueError("no instances listed")
    return out


def read_lease(text: str) -> dict:
    d = json.loads(text)
    if d["enforced_by"] not in ("signer", "key-service"):
        raise ValueError("enforced_by must be signer or key-service")
    if d["renewals"] not in ("open", "closed"):
        raise ValueError("renewals must be open or closed")
    renewed = when(d["renewed_at"])
    ttl = number(d["ttl_seconds"], 1, 604800, "ttl_seconds")
    return {"key": name(d["key"], "key"), "holder": name(d["holder"], "holder"), "renewed": renewed, "renewed_text": d["renewed_at"],
            "ends": renewed + timedelta(seconds=ttl), "open": d["renewals"] == "open",
            "in_signer": d["enforced_by"] == "signer"}


def read_status(text: str) -> dict:
    d = json.loads(text)

    def one(s):
        i = s["sync_info"]
        return {"height": int(number(i["latest_block_height"], 1, 1e15, "height")),
                "time": when(i["latest_block_time"]), "catching_up": flag(i["catching_up"], "catching_up"),
                "network": name(s["node_info"]["network"], "network")}
    sentries = {name(k, "node name"): one(v) for k, v in d.items() if k != "standby"}
    if len(sentries) < 2:
        raise ValueError("two sentries are needed: a single one may be cut off together with the old host")
    return {"sentries": sentries, "standby": one(d["standby"])}


SAMPLE = re.compile(r"^([a-zA-Z_:][\w:]*)(?:\{(.*)\})?\s+(\S+)(?:\s+\d+)?$")
LABEL = re.compile(r'(\w+)="((?:[^"\\]|\\.)*)"')


def read_metrics(text: str) -> dict:
    series = {}
    for line in text.splitlines():
        m = SAMPLE.match(line.strip())
        if m:
            labels = dict(LABEL.findall(m[2] or ""))
            labels.pop("chain_id", None)
            series[(m[1].removeprefix("cometbft_consensus_"), *sorted(labels.values()))] = m[3]

    def get(key, low, high):
        found = [v for k, v in series.items() if k[0] == key[0] and set(key[1:]) <= set(k[1:])]
        if len(found) != 1:
            raise ValueError(f"expected one cometbft_consensus_{key[0]} series, found {len(found)}")
        return number(found[0], low, high, key[0])
    total = get(("validators_power",), 1, 1e18)
    blocks = get(("block_interval_seconds_count",), 1, 1e15)
    power = get(("validator_power",), 1, total)
    return {"total": total, "missing": get(("missing_validators_power",), 0, total), "power": power,
            "last_signed": int(get(("validator_last_signed_height",), 0, 1e15)),
            "block_s": number(get(("block_interval_seconds_sum",), 0, 1e18) / blocks, 0.05, 3600, "block interval"),
            "precommit": get(("round_voting_power_percent", "precommit"), 0, 1)}


def read_chain(text: str) -> dict:
    d = json.loads(text)
    p, s = d["slashing_params"], d["signing_info"]
    window = int(number(p["signed_blocks_window"], 1, 1e9, "signed_blocks_window"))
    least = number(p["min_signed_per_window"], 0, 1, "min_signed_per_window")
    if not re.fullmatch(r"[0-9A-F]{40}", s["address"]):
        raise ValueError("signing_info.address is not 40 hex digits in capitals")
    return {"chain_id": name(d["chain_id"], "chain_id"), "address": s["address"], "window": window, "allowed": window - round(least * window),
            "double": number(p["slash_fraction_double_sign"], 0, 1, "slash_fraction_double_sign"),
            "down": number(p["slash_fraction_downtime"], 0, 1, "slash_fraction_downtime"),
            "tombstoned": flag(s["tombstoned"], "tombstoned"),
            "jailed_until": when(s["jailed_until"]) if s.get("jailed_until") else None,
            "missed": int(number(s["missed_blocks_counter"], 0, window, "missed_blocks_counter")),
            "start_height": int(number(s["start_height"], 0, 1e15, "start_height")),
            "tokens": number(d["validator"]["tokens"], 0, 1e18, "tokens")}


def read_old_state(text: str) -> dict:
    d = json.loads(text)
    height = int(number(d["height"], 1, 1e15, "height"))
    step = int(number(d["step"], 0, 3, "step"))
    if step and not (isinstance(d.get("signature"), str) and isinstance(d.get("signbytes"), str)
                     and d["signature"] and d["signbytes"]):
        raise ValueError("a state with a step needs its signature and signbytes")
    out = {"height": str(height), "round": int(number(d["round"], 0, 1e6, "round")), "step": step}
    return out | ({"signature": d["signature"], "signbytes": d["signbytes"]} if step else {})


def read_report(text: str) -> dict:
    raw = bytes.fromhex("".join(text.split()))
    return snp.read_report(raw) | {"raw": raw}


def read_policy(text: str) -> dict:
    d = json.loads(text)
    key = serialization.load_pem_public_key(d["chip_public_key"].encode())
    if not isinstance(key, ec.EllipticCurvePublicKey) or key.curve.name != "secp384r1":
        raise ValueError("chip_public_key is not a P-384 key")
    images = d["allowed_images"]
    if not isinstance(images, dict) or not images:
        raise ValueError("allowed_images is empty")
    sb = d["standby"]
    url = d["sentry_url"]
    if not re.fullmatch(r"https?://[A-Za-z0-9.:-]+", url):
        raise ValueError("sentry_url is not a plain address")
    return {"chip_key": key, "images": {v: k for k, v in images.items()},
            "tcb": {k: int(number(d["minimum_tcb"][k], 0, 255, k)) for k in snp.TCB_BYTES},
            "expected": snp.report_data(d["nonce"], sb["public_key"]),
            "skew": number(d["max_clock_skew_seconds"], 0, 3600, "max_clock_skew_seconds"),
            "standby": name(sb["statefulset"], "statefulset"), "sentry_url": url}


READERS = {"kube": read_kube, "host": read_host, "lease": read_lease, "status": read_status, "metrics": read_metrics,
           "chain": read_chain, "old_state": read_old_state, "report": read_report, "policy": read_policy}


@dataclass
class Facts:
    now: datetime
    validator: str
    at: dict = field(default_factory=dict)
    problems: dict = field(default_factory=dict)
    data: dict = field(default_factory=dict)

    def __getattr__(self, key):  # facts.lease is None when the lease could not be read
        if key in READERS:
            return self.data.get(key)
        raise AttributeError(key)


def read(bundle: dict) -> Facts:
    f = Facts(when(bundle["now"]), name(bundle["validator"], "validator"))
    for key, reader in READERS.items():
        a = bundle["artefacts"].get(key) or {"captured_at": bundle["now"], "text": ""}
        if not a["text"].strip():
            f.problems[key] = "nothing here"
            continue
        try:
            at = when(a["captured_at"])
            if at > f.now:
                raise ValueError(f"read at {stamp(at)}, which is later than the clock")
            f.data[key], f.at[key] = reader(a["text"]), at
        except json.JSONDecodeError as e:
            f.problems[key] = f"not JSON: {e.msg} in line {e.lineno}"
        except KeyError as e:
            f.problems[key] = f"field {e} is missing"
        except BAD as e:
            f.problems[key] = f"cannot be read: {str(e)[:160]}"
    return f
