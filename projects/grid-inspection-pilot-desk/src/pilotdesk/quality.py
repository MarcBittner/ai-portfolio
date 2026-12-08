"""Data-reality check on a customer's inspection export before any model score is trusted:
asset references that do not match the GIS register, photos taken far from their asset,
duplicate rows and missing timestamps. `clean` applies the fixes the report proposes."""

from __future__ import annotations

import math
import re

DRIFT_M = 75.0
_REF = re.compile(r"^([A-Za-z]+)[\s\-_]*0*(\d+)$")


def normalize(ref: str) -> str | None:
    m = _REF.match(ref.strip())
    return f"{m[1].upper()}-{int(m[2]):04d}" if m else None


def meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    dy = (lat2 - lat1) * 111_000
    dx = (lon2 - lon1) * 111_000 * math.cos(math.radians((lat1 + lat2) / 2))
    return math.hypot(dx, dy)


def clean(ds: dict) -> dict:
    assets = {a["id"]: a for a in ds["assets"]}
    images, seen = {}, set()
    dup_rows = 0
    for img in ds["images"]:
        if img["image_id"] in seen:
            dup_rows += 1
            continue
        seen.add(img["image_id"])
        exact = img["asset_ref"] in assets
        resolved = img["asset_ref"] if exact else normalize(img["asset_ref"])
        asset = assets.get(resolved) if resolved else None
        drift = meters(img["lat"], img["lon"], asset["lat"], asset["lon"]) if asset else None
        images[img["image_id"]] = {**img, "asset_id": asset["id"] if asset else None, "exact": exact,
                                   "drift_m": round(drift, 1) if drift is not None else None,
                                   "gps_review": drift is not None and drift > DRIFT_M}
    dets, keys = [], set()
    for d in ds["detections"]:
        k = (d["image_id"], d["cls"], d["conf"])
        if k not in keys:
            keys.add(k)
            dets.append(d)
    return {"images": images, "detections": dets, "dup_rows": dup_rows}


def report(ds: dict) -> dict:
    c = clean(ds)
    imgs = list(c["images"].values())
    n = len(imgs)
    exact = sum(i["exact"] for i in imgs)
    matched = sum(i["asset_id"] is not None for i in imgs)
    unmatched = [i["asset_ref"] for i in imgs if i["asset_id"] is None]
    drift = sum(i["gps_review"] for i in imgs)
    no_time = sum(i["captured"] is None for i in imgs)
    fixes = []
    if matched - exact:
        fixes.append({"issue": "asset_id_format", "count": matched - exact,
                      "fix": "normalise the reference (prefix, zero padding) and match it to the GIS register"})
    if unmatched:
        fixes.append({"issue": "asset_not_in_register", "count": len(unmatched),
                      "fix": "hold these findings and ask the customer for a register refresh; no work order until matched"})
    if drift:
        fixes.append({"issue": "gps_far_from_asset", "count": drift,
                      "fix": f"keep the finding, flag for a reviewer: photo is more than {int(DRIFT_M)} m from its asset"})
    if c["dup_rows"]:
        fixes.append({"issue": "duplicate_rows", "count": c["dup_rows"],
                      "fix": "drop repeated image ids and repeated detections before scoring"})
    if no_time:
        fixes.append({"issue": "missing_timestamp", "count": no_time,
                      "fix": "accept; ordering of repeat inspections falls back to the file name"})
    return {"images": n, "rows": len(ds["images"]), "exact_match": exact, "matched_after_fix": matched,
            "unmatched": len(unmatched), "unmatched_refs": sorted(set(unmatched))[:8], "gps_review": drift,
            "duplicate_rows": c["dup_rows"], "missing_timestamp": no_time,
            "match_rate_raw": round(exact / n, 3), "match_rate_clean": round(matched / n, 3), "fixes": fixes}
