"""Simulated warehouse devices, the ring rollout with its health gate, and the rule diagnosis."""

PREVIOUS = "ui:4.7.2"

SITES = ("bench", "reno", "dallas", "columbus")

KINDS = ("pack-station touchscreen", "scale kiosk", "handheld scanner")

RINGS = [
    {"name": "Ring 0 · test bench", "sites": ("bench",), "per_site": 3, "max_failed": 0},
    {"name": "Ring 1 · one warehouse", "sites": ("reno",), "per_site": 8, "max_failed": 0},
    {"name": "Ring 2 · all warehouses", "sites": ("dallas", "columbus"), "per_site": 12, "max_failed": 1},
]

CHECKS = [
    ("container", "UI container is running"),
    ("network", "device reaches the API through the site firewall"),
    ("contract", "API answers every call the new UI makes"),
    ("screen", "UI renders its first screen"),
]

CAUSES = {
    "firewall_blocked": "The site firewall drops the port the new build uses",
    "api_contract": "The UI calls an API version the server does not serve yet",
    "disk_full": "The device has no room for the new image",
    "ssh_unreachable": "The deploy job cannot log in to the device over SSH",
}

SIGNATURES = {
    "firewall_blocked": "connect: connection timed out",
    "api_contract": "404 Not Found",
    "disk_full": "no space left on device",
    "ssh_unreachable": "Permission denied (publickey)",
}

FAILED_CHECK = {"firewall_blocked": "network", "api_contract": "contract", "disk_full": "container", "ssh_unreachable": "container"}

LOG = {
    "firewall_blocked": "ui[1]: GET https://device-api.internal:8443/health\nui[1]: dial tcp 10.40.0.12:8443: connect: connection timed out",
    "api_contract": "ui[1]: GET https://device-api.internal/api/v3/scale/reading\nui[1]: HTTP 404 Not Found (server offers /api/v2)",
    "disk_full": "dockerd: pulling ui:{tag}\ndockerd: failed to register layer: write /var/lib/docker: no space left on device",
    "ssh_unreachable": "deploy: ssh deploy@{device}\ndeploy: Permission denied (publickey).",
}

RELEASES = {
    "port-move": {
        "label": "4.8.0: device API moves to port 8443",
        "tag": "4.8.0",
        "change": "The UI now talks to the device API on port 8443 instead of 443.",
        "fault": "firewall_blocked",
        "hits": {"reno": "all"},
        "fix": "allow outbound 8443 from the device VLAN at the reno firewall",
        "diff": "# /etc/nftables.conf  (site: reno)\n chain device_vlan_out {\n   ip daddr 10.40.0.12 tcp dport 443 accept\n+  ip daddr 10.40.0.12 tcp dport 8443 accept\n   drop\n }",
    },
    "new-endpoint": {
        "label": "4.9.0: UI reads scales through API v3",
        "tag": "4.9.0",
        "change": "The UI now calls /api/v3/scale/reading. The API deploy is still on v2.",
        "fault": "api_contract",
        "hits": {"bench": "all", "reno": "all", "dallas": "all", "columbus": "all"},
        "fix": "deploy the API with v3 before the UI",
        "diff": "# .github/workflows/release.yml\n   ui-rollout:\n-    needs: [ui-build]\n+    needs: [ui-build, api-deploy-v3]",
    },
    "big-image": {
        "label": "5.0.0: new base image, 900 MB larger",
        "tag": "5.0.0",
        "change": "The base image changed and old kiosks have little free disk.",
        "fault": "disk_full",
        "hits": {"dallas": "kiosks", "columbus": "kiosks"},
        "fix": "prune unused images on each device before the pull",
        "diff": "# deploy/pre-pull.sh\n+docker image prune --all --force --filter 'until=168h'\n docker pull \"$IMAGE\"",
    },
    "good": {
        "label": "4.7.3: label printing bug fix",
        "tag": "4.7.3",
        "change": "A small fix to the label print screen.",
        "fault": None,
        "hits": {},
        "fix": "",
        "diff": "",
    },
}


def devices(ring: dict) -> list[dict]:
    return [{"id": f"{site}-{n:02d}", "site": site, "kind": KINDS[(n - 1) % len(KINDS)]}
            for site in ring["sites"] for n in range(1, ring["per_site"] + 1)]


def _hit(release: dict, dev: dict) -> bool:
    scope = release["hits"].get(dev["site"])
    return scope == "all" or (scope == "kiosks" and dev["kind"] == "scale kiosk")


def probe(release: dict, dev: dict, fixed: bool) -> dict:
    fault = release["fault"] if not fixed and _hit(release, dev) else None
    checks = {key: True for key, _ in CHECKS}
    log = f"ui[1]: {release['tag']} started\nui[1]: first screen rendered, API ok"
    if fault:
        broken = FAILED_CHECK[fault]
        checks[broken] = False
        checks["screen"] = False
        log = LOG[fault].format(tag=release["tag"], device=dev["id"])
    return {**dev, "checks": checks, "healthy": all(checks.values()), "log": log}


def classify(log: str) -> str | None:
    return next((cause for cause, sig in SIGNATURES.items() if sig in log), None)


def rollout(release_id: str, fixed: bool = False) -> dict:
    release = RELEASES[release_id]
    stages = [
        {"name": "Build and unit tests (.NET API, Angular UI)", "status": "passed"},
        {"name": f"Build container image ui:{release['tag']}", "status": "passed"},
        {"name": "Scan and sign image", "status": "passed"},
    ]
    rings, halted, failed, updated = [], False, [], 0
    for ring in RINGS:
        if halted:
            rings.append({"name": ring["name"], "status": "not started", "devices": [], "max_failed": ring["max_failed"]})
            continue
        results = [probe(release, d, fixed) for d in devices(ring)]
        bad = [r for r in results if not r["healthy"]]
        updated += len(results)
        if len(bad) > ring["max_failed"]:
            halted, failed = True, bad
            status = "rolled back"
        else:
            status = "healthy"
        rings.append({"name": ring["name"], "status": status, "devices": results, "max_failed": ring["max_failed"]})
    total = sum(len(devices(r)) for r in RINGS)
    return {
        "release": release_id, "label": release["label"], "change": release["change"], "fixed": fixed,
        "stages": stages, "rings": rings, "halted": halted,
        "failed": [{"id": f["id"], "site": f["site"], "kind": f["kind"], "log": f["log"]} for f in failed],
        "summary": {
            "devices_total": total, "devices_touched": updated, "devices_failed": len(failed),
            "devices_never_touched": total - updated,
            "running": PREVIOUS if halted else f"ui:{release['tag']}",
        },
    }


def rule_diagnosis(failed: list[dict]) -> dict:
    by_cause: dict[str, list[str]] = {}
    for d in failed:
        cause = classify(d["log"])
        if cause:
            by_cause.setdefault(cause, []).append(d["id"])
    if not by_cause:
        return {"cause": "", "devices": []}
    cause = max(by_cause, key=lambda c: len(by_cause[c]))
    return {"cause": cause, "devices": by_cause[cause]}


def verify(answer: dict, failed: list[dict]) -> list[dict]:
    logs = {d["id"]: d["log"] for d in failed}
    cause = answer.get("cause")
    cited = answer.get("devices")
    cited = [str(c) for c in cited] if isinstance(cited, list) else []
    unknown = [c for c in cited if c not in logs]
    unproven = [c for c in cited if c in logs and classify(logs[c]) != cause]
    return [
        {"rule": "cause is one the runbook knows", "ok": cause in CAUSES, "detail": str(cause)},
        {"rule": "at least one device is cited", "ok": bool(cited), "detail": f"{len(cited)} cited"},
        {"rule": "every cited device actually failed", "ok": not unknown, "detail": "not in the failed list: " + ", ".join(unknown) if unknown else "all found"},
        {"rule": "each cited log shows that cause", "ok": bool(cited) and not unproven and not unknown,
         "detail": "log does not show it: " + ", ".join(unproven) if unproven else "checked line by line"},
    ]
