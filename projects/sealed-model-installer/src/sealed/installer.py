"""Pre-install checks, the fixes for them, and the simulated install. Every verdict here is plain code."""

from __future__ import annotations

import hashlib
import json

from . import release as rel
from .environment import Environment

CHECKS = {
    "BUNDLE": "Every artifact matches the released digest",
    "REGISTRY": "Images come from the partner's own registry",
    "WEIGHTS": "Model weights ship in the bundle",
    "TELEMETRY": "Nothing is reported back to the vendor",
    "LICENSE": "Licence is checked without a network call",
    "ACCESS": "Vendor has no standing access",
    "KEYS": "Partner owns the encryption key",
    "MODEL_CALLS": "Only agreed data reaches an outside model",
    "GPU": "Every engine fits on the partner's GPUs",
}


class Blocked(RuntimeError):
    pass


def connections(env: Environment) -> list[dict]:
    """Every outbound connection this configuration would open, and what it carries."""
    out = []

    def add(src, dst, carries):
        out.append({"from": src, "to": dst, "carries": carries})

    add("cluster", env.network.internal_registry or rel.PUBLIC_REGISTRY, "container images (pull)")
    if env.install.weights_from == "public-hub":
        add("job-worker", rel.PUBLIC_HUB, "model weights (download)")
    if env.install.telemetry:
        add("inference-api", rel.VENDOR_TELEMETRY, "usage events with job names")
    if env.install.license_check == "online":
        add("inference-api", rel.VENDOR_LICENSE, "licence id and host names")
    if env.install.vendor_access == "standing":
        add("support-agent", rel.VENDOR_SUPPORT, "an open remote session")
    for task, where in sorted(env.install.tasks.items()):
        if where == "frontier":
            add("llm-router", rel.MODEL_API, rel.TASKS[task])
    return out


def place(env: Environment) -> tuple[dict[str, int], list[str]]:
    """Largest engine first, onto the GPU with the least room that still holds it."""
    free = list(env.gpus_gb)
    placed, unplaced = {}, []
    for engine in sorted(set(env.install.engines), key=lambda e: (-rel.ENGINES[e], e)):
        need = rel.ENGINES[engine]
        fits = [i for i, f in enumerate(free) if f >= need]
        if not fits:
            unplaced.append(engine)
            continue
        i = min(fits, key=lambda i: free[i])
        free[i] -= need
        placed[engine] = i
    return placed, unplaced


def bundle_digests(env: Environment) -> list[dict]:
    wanted = ["image/" + i for i in rel.IMAGES] + ["weights/" + e for e in sorted(set(env.install.engines))]
    released = rel.manifest()
    rows = []
    for name in wanted:
        data = rel.artifact(name)
        if name in env.altered_in_transfer:
            data += b"\x00"
        rows.append({"artifact": name, "released": released[name], "received": rel.digest(data)})
    return rows


def findings(env: Environment) -> list[dict]:
    out = []

    def add(code, detail, fix):
        out.append({"code": code, "title": CHECKS[code], "detail": detail, "fix": fix})

    bad = [r["artifact"] for r in bundle_digests(env) if r["released"] != r["received"]]
    if bad:
        add("BUNDLE", f"{', '.join(bad)} does not match the release manifest.", "Transfer the bundle again from the release and re-verify it.")
    if not env.network.internal_registry:
        add("REGISTRY", f"No internal registry is set, so the cluster would pull from {rel.PUBLIC_REGISTRY}.", "Mirror the images into the partner's registry before install.")
    if env.install.weights_from == "public-hub":
        add("WEIGHTS", f"Weights would be downloaded from {rel.PUBLIC_HUB} at start.", "Ship the weights inside the signed bundle.")
    if env.install.telemetry:
        add("TELEMETRY", f"Usage events with job names would be sent to {rel.VENDOR_TELEMETRY}.", "Turn telemetry off; keep metrics inside the partner's monitoring.")
    if env.install.license_check == "online":
        add("LICENSE", f"The service would call {rel.VENDOR_LICENSE} with host names.", "Use a signed offline licence file.")
    if env.install.vendor_access == "standing":
        add("ACCESS", f"A support agent would hold an open session to {rel.VENDOR_SUPPORT}.", "Remove it; support gets a time-limited session only when the partner opens one.")
    if env.keys.encryption_key_owner != "partner":
        add("KEYS", "Data at rest would be encrypted with a key the vendor holds.", "Bind storage to a key created and held by the partner.")
    frontier = sorted(t for t, w in env.install.tasks.items() if w == "frontier")
    if frontier:
        problems = [f"{t} sends {rel.TASKS[t]}, which the agreement does not allow out" for t in frontier if rel.TASKS[t] not in env.agreement.may_leave]
        if env.keys.model_api_key_owner != "partner":
            problems.append("the model API key is not the partner's own")
        if rel.MODEL_API not in env.network.allow_egress:
            problems.append(f"{rel.MODEL_API} is not on the partner's egress allowlist")
        if problems:
            add("MODEL_CALLS", "; ".join(problems) + ".", "Run those tasks on the open-weight model inside the environment.")
    _, unplaced = place(env)
    if unplaced:
        need = ", ".join(f"{e} ({rel.ENGINES[e]} GB)" for e in unplaced)
        add("GPU", f"No GPU has room for {need}. GPUs: {', '.join(map(str, env.gpus_gb))} GB.", "Install without that engine for now and add a larger GPU later.")
    return out


def apply_fixes(env: Environment) -> Environment:
    """The sealed version of the requested install. Re-checked by the caller, never assumed to work."""
    fixed = env.model_copy(deep=True)
    codes = {f["code"] for f in findings(env)}
    if "BUNDLE" in codes:
        fixed.altered_in_transfer = []
    if "REGISTRY" in codes:
        fixed.network.internal_registry = "registry.partner.internal"
    fixed.install.weights_from = "bundle"
    fixed.install.telemetry = False
    fixed.install.license_check = "offline-file"
    fixed.install.vendor_access = "none"
    fixed.keys.encryption_key_owner = "partner"
    if "MODEL_CALLS" in codes:
        fixed.install.tasks = {t: "open-weight" for t in fixed.install.tasks}
    if "GPU" in codes:
        _, unplaced = place(fixed)
        fixed.install.engines = [e for e in fixed.install.engines if e not in unplaced]
    return fixed


def plan_hash(env: Environment) -> str:
    return hashlib.sha256(json.dumps(env.model_dump(), sort_keys=True).encode()).hexdigest()[:16]


def plan(env: Environment) -> dict:
    found = findings(env)
    codes = {f["code"] for f in found}
    placed, _ = place(env)
    after = apply_fixes(env) if found else env
    return {
        "partner": env.partner,
        "release": rel.VERSION,
        "checks": [{"code": c, "title": t, "status": "fail" if c in codes else "pass"} for c, t in CHECKS.items()],
        "findings": found,
        "ready": not found and bool(placed),
        "plan_hash": plan_hash(env),
        "connections": connections(env),
        "placement": [{"engine": e, "needs_gb": rel.ENGINES[e], "gpu": i, "gpu_gb": env.gpus_gb[i]} for e, i in placed.items()],
        "sealed": {"environment": after.model_dump(), "findings_left": len(findings(after))},
    }


def install(env: Environment, approver: str, approved_hash: str) -> list[dict]:
    """Simulated install. Returns the evidence rows the report is built from."""
    if findings(env):
        raise Blocked("install refused: the pre-install checks have not all passed")
    if not approver.strip():
        raise Blocked("install refused: a named approver on the partner side is required")
    if approved_hash != plan_hash(env):
        raise Blocked("install refused: the plan changed after it was approved")
    ev: list[dict] = []

    def add(kind, text, **data):
        ev.append({"id": f"E{len(ev) + 1}", "kind": kind, "text": text, "data": data})

    add("approval", f"{approver.strip()[:80]} approved plan {approved_hash}.", approver=approver.strip()[:80], plan_hash=approved_hash)
    for r in bundle_digests(env):
        add("digest", f"{r['artifact']} received with sha256 {r['received'][:12]}, matching the release.", **r)
    add("key", f"Storage encrypted with a key held by the {env.keys.encryption_key_owner}.", owner=env.keys.encryption_key_owner)
    add("access", "No vendor account, agent or remote session was created.", vendor_access=env.install.vendor_access)
    add("telemetry", "Telemetry is off; metrics stay in the partner's monitoring.", telemetry=env.install.telemetry)
    allowed = set(env.network.allow_egress) | {env.network.internal_registry}
    for c in connections(env):
        inside = c["to"] == env.network.internal_registry
        where = "inside the environment" if inside else "outside, on the partner's allowlist"
        add("connection", f"{c['from']} connected to {c['to']} ({where}) carrying {c['carries']}.", inside=inside, allowed=c["to"] in allowed, agreed=env.agreement.may_leave, **c)
    add("egress-probe", "A probe from inside the service to an address on the public internet was refused by the default-deny policy.", reached=False)
    for p in plan(env)["placement"]:
        add("placement", f"Engine {p['engine']} ({p['needs_gb']} GB) loaded on GPU {p['gpu']} ({p['gpu_gb']} GB).", **p)
    return ev
