"""Plays the update against the kit's facts, printing what the field engineer would see."""

from .plan import kit, plan, services


def rehearse(kit_id: str, fixes) -> dict:
    p = plan(kit_id, fixes)
    k = kit(kit_id)
    failed = {c["id"]: c for c in p["checks"] if not c["ok"]}
    log = ["$ ./deploy.sh", "== verify files", "SHA256SUMS: OK", "== load images"]
    if "media" in failed:
        return result(p, False, log[:1] + ["cp: error writing to drive: No space left on device"])
    if "disk" in failed:
        log.append(f"ctr: failed to extract layer: write /var/lib/rancher: no space left on device  ({p['kit']})")
        return result(p, False, log)
    log += [f"unpacking {i['ref']} ... done" for i in p["images"]]
    log.append("== check manifests against this cluster")
    if "api" in failed:
        log.append('error: resource mapping not found for name: "ingest": no matches for kind '
                   '"HorizontalPodAutoscaler" in version "autoscaling/v2beta2"')
        return result(p, False, log + ["update stopped: nothing was changed"])
    if "migrate" in p["fixes"]:
        log += ["== database migration 4.1", "ALTER TABLE"]
    log.append("== apply")
    names = [s["service"] for s in services(k, set(p["fixes"]))]
    log += [f"deployment.apps/{n} configured" for n in names]
    pods = {n: ("Running", "") for n in names}
    if "registry" in failed:
        pods["cache"] = ("ImagePullBackOff", ('Failed to pull image "docker.io/library/redis:7.4": dial tcp: '
                                             "lookup registry-1.docker.io: no such host"))
    if "arch" in failed:
        pods["video-tiler"] = ("CrashLoopBackOff", "exec /usr/local/bin/tiler: exec format error")
    if "path" in failed:
        pods["ingest"] = ("CrashLoopBackOff", 'ERROR: column "confidence" of relation "tracks" does not exist')
    log.append("$ kubectl -n platform get pods")
    log += [f"{n}-7c9f   {'1/1' if s == 'Running' else '0/1'}   {s}" for n, (s, _) in pods.items()]
    log += [f"{n}: {msg}" for n, (_, msg) in pods.items() if msg]
    ok = all(s == "Running" for s, _ in pods.values())
    log.append("update complete" if ok else "update failed: rolled back")
    return result(p, ok, log)


def result(p, ok, log):
    return {"ok": ok, "from": p["from"], "to": p["to"], "running": p["to"] if ok else p["from"], "log": log}
