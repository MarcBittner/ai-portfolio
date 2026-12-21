from __future__ import annotations

from copy import deepcopy

ZONES = ["internet", "edge", "service", "key", "data"]
ZONE_RANK = {z: i for i, z in enumerate(ZONES)}
KINDS = ["external", "process", "store", "signer"]
AUTHN = ["none", "token", "mtls", "mfa"]
TRANSPORT = ["plain", "tls", "mtls"]
AUTHZ = ["none", "role", "object"]
ENCRYPT = ["none", "disk", "field"]
PRIV = ["broad", "least"]

COMPONENT_FIELDS = {
    "authn": AUTHN,
    "audit": [True, False],
    "validates_input": [True, False],
    "priv": PRIV,
    "encrypt": ENCRYPT,
    "restore_tested": [True, False],
    "keys_in_hsm": [True, False],
    "policy_checks": [True, False],
    "quorum": [1, 2, 3],
}
FLOW_FIELDS = {
    "transport": TRANSPORT,
    "signed": [True, False],
    "authz": AUTHZ,
    "ratelimit": [True, False],
}


def _c(cid, name, kind, zone, **kw):
    base = {
        "id": cid, "name": name, "kind": kind, "zone": zone, "authn": "mtls", "audit": True,
        "validates_input": True, "priv": "least", "encrypt": "field", "restore_tested": True,
        "keys_in_hsm": True, "policy_checks": True, "quorum": 2,
    }
    base.update(kw)
    return base


def _f(fid, src, dst, label, data, **kw):
    base = {"id": fid, "src": src, "dst": dst, "label": label, "data": data,
            "transport": "mtls", "signed": True, "authz": "object", "ratelimit": True}
    base.update(kw)
    return base


def sample_withdrawal_v1() -> dict:
    return {
        "name": "Withdrawal path v1 (as drawn by the team)",
        "summary": "Customer withdrawals: app to API, PSBT builder, signer, ledger. Drawn quickly for a launch.",
        "components": [
            _c("app", "Customer app", "external", "internet", authn="token"),
            _c("api", "Withdrawal API", "process", "edge", authn="token", priv="broad", audit=False, validates_input=False),
            _c("psbt", "PSBT builder", "process", "service", authn="token", audit=False),
            _c("signer", "Signing service", "signer", "key", keys_in_hsm=False, policy_checks=False, quorum=1),
            _c("ledger", "Balance ledger", "store", "data", encrypt="disk", restore_tested=False, audit=False),
            _c("node", "Bitcoin node RPC", "process", "service", authn="token"),
        ],
        "flows": [
            _f("f1", "app", "api", "Withdrawal request", "pii", transport="tls", authz="role", ratelimit=False),
            _f("f2", "api", "psbt", "Approved withdrawal", "balance", transport="plain", signed=False, authz="role"),
            _f("f3", "psbt", "signer", "Unsigned PSBT", "tx", transport="tls", signed=False, authz="none"),
            _f("f4", "api", "ledger", "Debit balance", "balance", transport="tls", authz="role"),
            _f("f5", "psbt", "node", "Broadcast signed tx", "tx", transport="plain", signed=False),
        ],
    }


def sample_withdrawal_v2() -> dict:
    d = sample_withdrawal_v1()
    d["name"] = "Withdrawal path v2 (after the first review)"
    d["summary"] = "Same path with mTLS, object-level authorization, HSM-backed 2-of-3 signing, field encryption and audit."
    for c in d["components"]:
        c.update(authn="mfa" if c["zone"] == "edge" else "mtls", audit=True, validates_input=True, priv="least",
                 encrypt="field", restore_tested=True, keys_in_hsm=True, policy_checks=True, quorum=2)
    for f in d["flows"]:
        f.update(transport="mtls", signed=True, authz="object", ratelimit=True)
    d["components"][0]["authn"] = "mfa"
    d["components"][-1]["authn"] = "mtls"
    for c in d["components"]:
        if c["id"] == "ledger":
            c["restore_tested"] = False
    return d


def sample_lightning() -> dict:
    return {
        "name": "Lightning hot wallet add-on (new product)",
        "summary": "A Lightning node with a hot key funds instant payouts; invoices arrive from partners.",
        "components": [
            _c("partner", "Partner payout system", "external", "internet", authn="token"),
            _c("gw", "Payout gateway", "process", "edge", authn="mtls"),
            _c("ln", "Lightning node", "signer", "key", keys_in_hsm=False, policy_checks=True, quorum=1, authn="mtls"),
            _c("chan", "Channel state store", "store", "data", encrypt="disk", restore_tested=False),
            _c("risk", "Limits and fraud service", "process", "service", authn="mtls", validates_input=False),
        ],
        "flows": [
            _f("l1", "partner", "gw", "Payout invoice", "tx", transport="tls", authz="role", ratelimit=False),
            _f("l2", "gw", "risk", "Limit check", "balance"),
            _f("l3", "gw", "ln", "Pay invoice", "tx", signed=False, authz="role"),
            _f("l4", "ln", "chan", "Channel state backup", "key", transport="tls"),
        ],
    }


SAMPLES = {"withdrawal-v1": sample_withdrawal_v1, "withdrawal-v2": sample_withdrawal_v2, "lightning": sample_lightning}


def sample(key: str) -> dict:
    return deepcopy(SAMPLES[key]())


def validate(design: dict) -> list[str]:
    errs: list[str] = []
    comps = design.get("components")
    flows = design.get("flows")
    if not isinstance(comps, list) or not comps:
        return ["components must be a non-empty list"]
    if not isinstance(flows, list):
        return ["flows must be a list"]
    ids = set()
    for c in comps:
        if c.get("id") in ids:
            errs.append(f"duplicate component {c.get('id')}")
        ids.add(c.get("id"))
        if c.get("kind") not in KINDS:
            errs.append(f"{c.get('id')}: kind must be one of {KINDS}")
        if c.get("zone") not in ZONES:
            errs.append(f"{c.get('id')}: zone must be one of {ZONES}")
        for k, allowed in COMPONENT_FIELDS.items():
            if k in c and c[k] not in allowed:
                errs.append(f"{c.get('id')}: {k} must be one of {allowed}")
    for f in flows:
        for end in ("src", "dst"):
            if f.get(end) not in ids:
                errs.append(f"{f.get('id')}: {end} {f.get(end)!r} is not a component")
        for k, allowed in FLOW_FIELDS.items():
            if k in f and f[k] not in allowed:
                errs.append(f"{f.get('id')}: {k} must be one of {allowed}")
    return errs
