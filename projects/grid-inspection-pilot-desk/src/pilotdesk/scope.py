"""Pre-sales sizing from a customer profile. Every figure comes from the tables below, which
are this demo's assumptions and are meant to be replaced by the real product's numbers."""

from __future__ import annotations

import math

PRESETS = {
    "transmission-helicopter": {
        "name": "Transmission utility, helicopter surveys", "dataset": "transmission",
        "asset_system": "maximo", "gis": "esri", "storage": "cloud-bucket", "imagery": ["rgb"],
        "images_per_month": 40000},
    "distribution-drone": {
        "name": "Distribution utility, drone surveys, imagery on a local share", "dataset": "distribution",
        "asset_system": "sap-pm", "gis": "qgis", "storage": "on-prem-share", "imagery": ["rgb", "thermal"],
        "images_per_month": 12000},
}
OPTIONS = {
    "asset_system": {"maximo": "Maximo-style work-order API", "sap-pm": "SAP PM", "spreadsheet": "Spreadsheet drop"},
    "gis": {"esri": "ArcGIS feature service", "qgis": "QGIS / PostGIS export", "none": "No GIS, CSV register"},
    "storage": {"cloud-bucket": "Cloud bucket", "on-prem-share": "Local file share"},
    "imagery": {"rgb": "Visible-light photos", "thermal": "Thermal", "lidar": "LiDAR point clouds"},
}
EFFORT = {
    "storage": {"cloud-bucket": (2.0, "Read-only role on the customer's bucket; imagery stays in place"),
                "on-prem-share": (5.0, "Small collector inside the customer network plus a firewall and egress review")},
    "gis": {"esri": (3.0, "Read the asset register from the feature service (read-only token)"),
            "qgis": (2.5, "Nightly export of the asset layer from the customer's database"),
            "none": (5.0, "Build the asset register from a CSV the customer maintains")},
    "asset_system": {"maximo": (6.0, "Create work orders through the work-order API with service-account auth"),
                     "sap-pm": (9.0, "Create maintenance notifications via the SAP gateway; longer change-control path"),
                     "spreadsheet": (2.0, "Write a dated CSV to a shared folder the planners already use")},
}
OUT_OF_REACH = {
    "thermal": "Thermal imagery: the demo's assumed models are trained on visible-light photos only",
    "lidar": "LiDAR point clouds: separate model and storage work, not part of a first pilot",
}
SECURITY_DAYS, ONPREM_SECURITY_DAYS, PILOT_RUN_DAYS = 3.0, 4.0, 3.0
PARALLEL_ENGINEERS = 1.5
HUMAN_SEC_PER_IMAGE, MACHINE_SEC_PER_IMAGE, REVIEW_SEC_PER_FLAG = 90, 1, 30


def resolve(preset: str, overrides: dict | None = None) -> dict:
    p = {**PRESETS[preset]}
    for k, v in (overrides or {}).items():
        if v is None or k not in p:
            continue
        if k == "images_per_month":
            p[k] = max(1000, min(int(v), 500_000))
        elif k == "imagery":
            p[k] = [x for x in v if x in OPTIONS["imagery"]] or ["rgb"]
        elif v in OPTIONS.get(k, {}):
            p[k] = v
    return p


def dq_days(q: dict) -> float:
    n = max(q["images"], 1)
    bad = 1 - q["match_rate_raw"]
    days = 1.0 + math.ceil(bad * 10) * 0.5
    days += 1.0 if q["gps_review"] / n > 0.05 else 0.0
    days += 0.5 if q["duplicate_rows"] else 0.0
    return days


def size(profile: dict, quality: dict, flagged_rate: float) -> dict:
    items = []
    for key in ("storage", "gis", "asset_system"):
        days, how = EFFORT[key][profile[key]]
        items.append({"item": OPTIONS[key][profile[key]], "kind": key, "days": days, "how": how})
    items.append({"item": "Data-quality remediation", "kind": "data", "days": dq_days(quality),
                  "how": f"{quality['unmatched']} unmatched asset refs, {quality['gps_review']} GPS outliers, "
                         f"{quality['duplicate_rows']} duplicate rows in the sample export"})
    onprem = profile["storage"] == "on-prem-share"
    items.append({"item": "Security and architecture review support", "kind": "security",
                  "days": SECURITY_DAYS + (ONPREM_SECURITY_DAYS if onprem else 0),
                  "how": "Questionnaire answers from the facts table" + ("; plus the on-premises collector review" if onprem else "")})
    items.append({"item": "Pilot run and read-out on the customer's labelled sample", "kind": "pilot",
                  "days": PILOT_RUN_DAYS, "how": "Score, tune the threshold, present per-class results"})
    total = math.fsum(i["days"] for i in items)
    weeks = math.ceil(total / (5 * PARALLEL_ENGINEERS))
    n = profile["images_per_month"]
    human_h = n * HUMAN_SEC_PER_IMAGE / 3600
    machine_h = n * (MACHINE_SEC_PER_IMAGE + flagged_rate * REVIEW_SEC_PER_FLAG) / 3600
    return {"items": items, "total_days": round(total, 1), "weeks": weeks,
            "out_of_reach": [OUT_OF_REACH[i] for i in profile["imagery"] if i in OUT_OF_REACH],
            "in_scope_imagery": [OPTIONS["imagery"][i] for i in profile["imagery"] if i not in OUT_OF_REACH],
            "monthly": {"images": n, "human_hours": round(human_h), "with_pilot_hours": round(machine_h),
                        "flagged_rate": round(flagged_rate, 3)}}
