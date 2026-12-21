"""A small simulated fleet: staged offline rollout with a health gate."""
from __future__ import annotations

from . import trust

TODAY = 400
SDK = "1.4.0"
DEVICES = [
    {"id": f"HH-{i:03d}", "kind": "android-handheld" if i % 3 else "linux-ipc", "site": ["press-hall", "paint-shop", "warehouse"][i % 3], "installed": {"en-US": 7, "asr-model": 12}, "last_seen_day": TODAY - (i % 2), "lic_days": 90 + i * 20, "temp_c": 41 + (i * 7) % 23, "wake_fa_per_hr": round(0.2 + (i * 13 % 7) / 10, 1)}
    for i in range(12)
]
DEVICES[4]["lic_days"] = -9
DEVICES[7]["last_seen_day"] = TODAY + 30
DEVICES[9]["installed"]["asr-model"] = 14
DEVICES[10]["temp_c"] = 87


def _license_for(dev: dict) -> dict:
    code = trust.activation_request(dev["id"], "n-" + dev["id"])
    return trust.issue_license(code, ["asr", "wake", "tts"], TODAY + dev["lic_days"])


def health() -> list[dict]:
    rows = []
    for d in DEVICES:
        lic = trust.check_license(_license_for(d), d["id"], TODAY, d["last_seen_day"])
        alerts = []
        if not lic["ok"]:
            alerts.append(lic["code"])
        elif d["lic_days"] < 30:
            alerts.append("LICENSE_EXPIRING")
        if d["temp_c"] > 80:
            alerts.append("THERMAL")
        if d["wake_fa_per_hr"] >= 0.8:
            alerts.append("WAKE_FALSE_ACCEPTS")
        rows.append({"id": d["id"], "kind": d["kind"], "site": d["site"], "license": lic["why"], "model": d["installed"]["asr-model"], "temp_c": d["temp_c"], "alerts": alerts, "status": "red" if lic["ok"] is False or "THERMAL" in alerts else ("amber" if alerts else "green")})
    return rows


def rollout(variant: str, wave_size: int = 3) -> dict:
    payload = b"asr-model-weights-v13" * 50
    if variant == "good":
        pack = trust.make_pack("asr-model", "model", 13, payload)
    elif variant == "tampered":
        pack = trust.make_pack("asr-model", "model", 13, payload)
        pack["payload"] = trust.base64.b64encode(payload[:-1] + b"X").decode()
    elif variant == "rogue":
        pack = trust.make_pack("asr-model", "model", 13, payload)
        pack["manifest"] = trust.sign(pack["manifest"]["doc"], trust.ROGUE)
    elif variant == "old":
        pack = trust.make_pack("asr-model", "model", 11, payload)
    elif variant == "new-sdk":
        pack = trust.make_pack("asr-model", "model", 13, payload, min_sdk="1.5.0")
    else:
        raise ValueError(variant)
    results, halted = [], False
    for i, d in enumerate(DEVICES):
        wave = i // wave_size + 1
        if halted:
            results.append({"id": d["id"], "wave": wave, "ok": None, "code": "HELD", "why": "wave not started: earlier wave failed its gate"})
            continue
        r = trust.apply_pack(pack, d["installed"], SDK)
        results.append({"id": d["id"], "wave": wave, **{k: r[k] for k in ("ok", "code", "why")}})
        if i % wave_size == wave_size - 1 and any(x["ok"] is False and x["wave"] == wave and x["code"] not in ("ROLLBACK",) for x in results):
            halted = True
    return {"variant": variant, "pack_version": pack["manifest"]["doc"]["version"], "halted": halted, "installed": sum(1 for r in results if r["ok"]), "failed": sum(1 for r in results if r["ok"] is False), "held": sum(1 for r in results if r["code"] == "HELD"), "results": results}
