"""The gate. One function of the visitor's choices: nothing is kept on the server, so no visitor sees another's changes."""
from __future__ import annotations

import functools
import hashlib
import json
from datetime import date, datetime, timedelta

import yaml

from . import data, ed25519

# A demo key made from a public string. A real vendor keeps its private key off the gate; the gate here uses only the public half to check.
_SEED = hashlib.sha256(b"sealed-release-gate demo signing key").digest()
PUBLIC_KEY = ed25519.public_key(_SEED)
FILES = ("values.yaml", "sbom.json")


def _json(value) -> bytes:
    return (json.dumps(value, indent=1, sort_keys=True) + "\n").encode()


@functools.lru_cache
def build(version: str) -> dict[str, bytes]:
    release = data.RELEASES[version]
    values = {name: {"image": w["image"], "replicas": w["replicas"]} for name, w in release["images"].items()}
    sbom = {
        "product": data.PRODUCT,
        "version": version,
        "images": [{"workload": name, "digest": w["digest"], "components": [{"name": n, "version": v} for n, v in release["parts"][name]]} for name, w in release["images"].items()],
    }
    files = {"values.yaml": yaml.safe_dump(values, sort_keys=False).encode(), "sbom.json": _json(sbom)}
    files["manifest.json"] = _json({"product": data.PRODUCT, "vendor": data.VENDOR, "version": version, "files": {n: hashlib.sha256(files[n]).hexdigest() for n in FILES}})
    files["manifest.sig"] = ed25519.sign(_SEED, files["manifest.json"]).hex().encode()
    return files


def received(version: str, changed: str | None) -> dict[str, bytes]:
    """The bundle as it arrives at the boundary; `changed` names a file in which one byte differs."""
    files = dict(build(version))
    if changed:
        raw = bytearray(files[changed])
        # the last hex digit or version digit, so the file still reads as text
        at = max(i for i, c in enumerate(raw) if chr(c).isdigit())
        raw[at] = ord("1" if raw[at] != ord("1") else "2")
        files[changed] = bytes(raw)
    return files


@functools.lru_cache
def check_signature(manifest: bytes, signature: bytes) -> bool:
    try:
        raw = bytes.fromhex(signature.decode("ascii"))
    except ValueError:
        return False
    return ed25519.verify(PUBLIC_KEY, manifest, raw)


def verify(files: dict[str, bytes]) -> dict:
    if not check_signature(files["manifest.json"], files["manifest.sig"]):
        return {"ok": False, "file": "manifest.json", "text": "Refused. The signature does not fit manifest.json and manifest.sig: one of the two was changed, or the vendor did not sign it."}
    manifest = json.loads(files["manifest.json"])
    for name in FILES:
        got = hashlib.sha256(files[name]).hexdigest()
        if got != manifest["files"][name]:
            return {"ok": False, "file": name, "text": f"Refused. {name} was changed: its SHA-256 is {got[:16]}…, the signed manifest says {manifest['files'][name][:16]}…"}
    return {"ok": True, "file": None, "text": "Ed25519 signature of manifest.json is good, and every file has the SHA-256 the manifest names."}


def pins(files: dict[str, bytes]) -> list[dict]:
    values = yaml.safe_load(files["values.yaml"])
    listed = {i["digest"] for i in json.loads(files["sbom.json"])["images"]}
    rows = []
    for name, w in values.items():
        ref = w["image"]
        found = ref.split("@", 1)[1] if "@sha256:" in ref else None
        problem = "named by a tag, not by a digest" if not found else "its digest is not in the SBOM" if found not in listed else None
        rows.append({"workload": name, "image": ref, "ok": problem is None, "problem": problem})
    return rows


def due_date(pain: int, lev: bool, irv: bool, evaluated: str, kev_due: str | None) -> tuple[str, str]:
    hours = data.TIMEFRAMES[pain][0 if lev and irv else 1 if lev else 2]
    # a day's end counts: 12 hours from a morning evaluation is that day
    by_table = (date.fromisoformat(evaluated) + timedelta(days=hours // 24)).isoformat()
    if kev_due and kev_due <= by_table:
        return kev_due, "VDR-TFR-KEV: the CISA catalogue's due date"
    column = "LEV + IRV" if lev and irv else "LEV + NIRV" if lev else "NLEV"
    span = f"{hours} hours" if hours < 24 else f"{hours // 24} days"
    return by_table, f"VDR-TFR-PVR: PAIN-{pain}, {column}, {span} from evaluation on {evaluated}"


def findings(files: dict[str, bytes], deviations: list[dict]) -> list[dict]:
    accepted = {d["finding"]: d for d in deviations}
    rows = []
    for image in json.loads(files["sbom.json"])["images"]:
        for part in image["components"]:
            for fid, package, affected, fixed, pain, lev, irv, evaluated, kev_due, title in data.ADVISORIES:
                if part["name"] != package or part["version"] not in affected:
                    continue
                due, rule = due_date(pain, lev, irv, evaluated, kev_due)
                overdue = due < data.GATE_DAY
                deviation = accepted.get(fid) if overdue else None
                status = "stops the release" if overdue and not deviation else "overdue, deviation recorded" if overdue else "open, not yet due"
                rows.append({
                    "id": fid, "title": title, "component": package, "version": part["version"], "fixed": fixed, "workload": image["workload"], "digest": image["digest"],
                    "pain": pain, "lev": lev, "irv": irv, "kev": kev_due is not None, "evaluated": evaluated, "due": due, "rule": rule, "overdue": overdue, "status": status, "deviation": deviation,
                })
    return sorted(rows, key=lambda r: (r["due"], r["id"]))


def check_deviation(d: dict) -> str | None:
    if len(d["reason"].strip()) < 20:
        return "reason: write at least 20 characters saying why the release may go on"
    if not d["approver"].strip():
        return "approver: name the person who accepts this"
    try:
        until = date.fromisoformat(d["until"])
    except ValueError:
        return "until: give a date as YYYY-MM-DD"
    days = (until - date.fromisoformat(data.GATE_DAY)).days
    if not 1 <= days <= 30:
        return f"until: the date must be 1 to 30 days after {data.GATE_DAY}"
    return None


def window(now: datetime) -> dict:
    day = now.replace(hour=data.WINDOW_HOUR, minute=0, second=0, microsecond=0)
    start = next(s for s in (day + timedelta(days=i) for i in range(-1, 9)) if s.weekday() in data.WINDOW_DAYS and s + timedelta(hours=4) > now)
    return {"open": start <= now, "opens": start.isoformat(), "rule": data.WINDOW_TEXT}


STEPS = ("Load the three images into the local registry", "Record the last good digests", "Upgrade gateway", "Upgrade api", "Upgrade worker", "Final health check")
WORKLOAD_STEPS = {2: "gateway", 3: "api", 4: "worker"}


def upgrade(version: str, done: int) -> dict:
    release = data.RELEASES[version]
    last_good = {n: data.digest(f"{n}-{data.INSTALLED}") for n in release["images"]}
    running = dict(last_good)
    log, minutes, failed = [], 0.0, None
    for i, title in enumerate(STEPS[:done]):
        entry = {"step": i + 1, "title": title, "ok": True, "note": "done"}
        name = WORKLOAD_STEPS.get(i)
        if name:
            count = release["images"][name]["replicas"]
            if release["unhealthy"] == name:
                failed = name
                # one of the pods is replaced first: that share of the work fails until the rollback has finished
                wait, back = 5, 3
                minutes = round((wait + back) * 1 / count, 1)
                entry.update(ok=False, note=f"health check failed: the first new {name} pod was not ready after {wait} minutes")
                log.append(entry)
                log.append({"step": i + 1, "title": "Roll back to the last good digests", "ok": True, "note": f"all workloads are on {data.INSTALLED} again after {back} more minutes; one of {count} {name} pods was down for {wait + back} minutes"})
                running = dict(last_good)
                break
            running[name] = release["images"][name]["digest"]
            entry["note"] = f"{count} pods replaced one at a time, health check passed"
        log.append(entry)
    budget = round(data.SLO_DAYS * 24 * 60 * (100 - data.SLO) / 100, 1)
    finished = bool(failed) or done >= len(STEPS)
    return {
        "steps": list(STEPS), "done": len([e for e in log if e["title"] in STEPS]), "log": log, "finished": finished, "rolled_back": bool(failed),
        "cluster": [{"workload": n, "pods": release["images"][n]["replicas"], "digest": running[n], "version": version if running[n] == release["images"][n]["digest"] else data.INSTALLED} for n in release["images"]],
        "budget": {"slo": data.SLO, "days": data.SLO_DAYS, "minutes": budget, "spent": minutes, "left": round(budget - minutes, 1)},
    }


def run(choice: dict) -> dict:
    version = choice["release"]
    files = received(version, choice.get("changed"))
    now = datetime.fromisoformat(data.NOW)
    signature = verify(files)
    out = {
        "release": version, "label": data.RELEASES[version]["label"], "installed": data.INSTALLED, "gate_day": data.GATE_DAY,
        "signature": signature, "pins": None, "findings": None, "window": None, "upgrade": None, "decision": "refused", "why": signature["text"],
    }
    if not signature["ok"]:
        return out
    out["pins"] = pins(files)
    bad = [p for p in out["pins"] if not p["ok"]]
    if bad:
        out["why"] = f"Refused. {bad[0]['workload']}: the image is {bad[0]['problem']}."
        return out
    out["findings"] = findings(files, choice.get("deviations") or [])
    blocking = [f for f in out["findings"] if f["status"] == "stops the release"]
    if blocking:
        out["decision"], out["why"] = "stopped", f"Stopped. {len(blocking)} finding(s) past the due date with no deviation: {', '.join(f['id'] for f in blocking)}."
        return out
    opens = datetime.fromisoformat(window(now)["opens"])
    out["window"] = window(opens if choice.get("at_window") else now)
    out["window"]["now"] = (opens if choice.get("at_window") else now).isoformat()
    if not out["window"]["open"]:
        out["decision"], out["why"] = "waiting", f"Passed the gate. It waits for the customer's change window: {data.WINDOW_TEXT}."
        return out
    out["upgrade"] = upgrade(version, choice.get("steps") or 0)
    up = out["upgrade"]
    if up["rolled_back"]:
        out["decision"], out["why"] = "rolled back", f"Rolled back to {data.INSTALLED}. The health check of {data.RELEASES[version]['unhealthy']} failed."
    elif up["finished"]:
        out["decision"], out["why"] = "installed", f"{version} is installed in the simulated cluster."
    else:
        out["decision"], out["why"] = "ready", "The window is open. The upgrade can run."
    return out
