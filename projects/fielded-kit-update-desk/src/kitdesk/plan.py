"""Preflight for updating a disconnected kit: what to carry, what will break, and how to fix it."""

from .data import KITS, OLD, PUBLIC, SERVICES, VERSION

# Kubernetes release that removed the API version the previous chart used for the ingest autoscaler.
# https://kubernetes.io/docs/reference/using-api/deprecation-guide/#v1-26
HPA_REMOVED = ("autoscaling/v2beta2", "autoscaling/v2", (1, 26))

FIXES = {
    "prune": "Remove 3.8.0 images from the kit",
    "drop-tiler": "Leave video-tiler out on this kit",
    "rewrite": "Point every image at the kit registry",
    "hpa": "Move the autoscaler to autoscaling/v2",
    "migrate": "Add the 4.1 database migration",
}


def kit(kit_id: str) -> dict:
    for k in KITS:
        if k["id"] == kit_id:
            return k
    raise KeyError(kit_id)


def version(text: str) -> tuple:
    return tuple(int(p) for p in text.split("."))


def services(k: dict, fixes: set) -> list:
    return [s for s in SERVICES if not (s["service"] == "video-tiler" and "drop-tiler" in fixes)]


def carried(k: dict, fixes: set) -> list:
    present = set(k["present"])
    return [s["image"] for s in services(k, fixes) if (s["image"]["name"], s["image"]["tag"]) not in present]


def target_ref(k: dict, image: dict, fixes: set) -> str:
    if image["ref"].startswith(PUBLIC) and "rewrite" not in fixes:
        return image["ref"]
    return f"{k['registry']}/{image['name']}:{image['tag']}"


def check(cid, title, ok, detail, fix=None):
    return {"id": cid, "title": title, "ok": ok, "detail": detail,
            "fix": fix, "fix_label": FIXES.get(fix) if fix else None}


def plan(kit_id: str, fixes) -> dict:
    k = kit(kit_id)
    fixes = set(fixes) & set(FIXES)
    images = carried(k, fixes)
    carry = sum(i["size_mb"] for i in images)
    # Each image is on disk twice during the update: the imported tar and the unpacked layers.
    need = carry * 2
    freed = sum(mb for _, _, mb in OLD) if "prune" in fixes else 0
    free = k["free_mb"] + freed

    wrong_arch = [i["name"] for i in images if k["arch"] not in i["arches"]]
    public = [s["image"]["ref"] for s in services(k, fixes)
              if target_ref(k, s["image"], fixes).startswith(PUBLIC)]
    old_api, new_api, removed_in = HPA_REMOVED
    hpa_ok = "hpa" in fixes or version(k["k8s"]) < removed_in
    path_ok = version(k["installed"]) >= (4, 1) or "migrate" in fixes

    checks = [
        check("media", "Bundle fits the transfer drive", carry <= k["media_mb"],
              f"{carry} MB to carry, drive holds {k['media_mb']} MB"),
        check("disk", "Disk space on the kit", need <= free,
              f"Needs {need} MB, {free} MB free", None if need <= free or "prune" in fixes else "prune"),
        check("arch", "Images match the processor", not wrong_arch,
              f"No {k['arch']} build of: {', '.join(wrong_arch)}" if wrong_arch else f"All images have {k['arch']}",
              "drop-tiler" if wrong_arch else None),
        check("registry", "Nothing pulls from the internet", not public,
              f"Still pulls {', '.join(public)}" if public else f"All images come from {k['registry']}",
              "rewrite" if public else None),
        check("api", f"Manifests are accepted by Kubernetes {k['k8s']}", hpa_ok,
              f"Autoscaler uses {new_api}" if hpa_ok else f"{old_api} was removed in 1.26",
              None if hpa_ok else "hpa"),
        check("path", f"Upgrade path {k['installed']} to {VERSION}", path_ok,
              "Database migration covered" if path_ok else "The 4.1 schema migration would be skipped",
              None if path_ok else "migrate"),
    ]
    # Optional service that no longer fits even after pruning: offer to leave it behind.
    disk = checks[1]
    if not disk["ok"] and not disk["fix"] and "drop-tiler" not in fixes:
        disk["fix"], disk["fix_label"] = "drop-tiler", FIXES["drop-tiler"]

    return {
        "kit": k["id"], "from": k["installed"], "to": VERSION, "fixes": sorted(fixes),
        "images": [{"name": i["name"], "tag": i["tag"], "size_mb": i["size_mb"], "digest": i["digest"],
                    "ref": target_ref(k, i, fixes)} for i in images],
        "skipped": [f"{n}:{t}" for n, t in k["present"]],
        "carry_mb": carry, "checks": checks, "ready": all(c["ok"] for c in checks),
    }
