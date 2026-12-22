"""Go/no-go checks, cloud-move readiness, team capacity and recurring problems."""
from . import data, dicom, hl7

PLAYBOOKS = {
    "views": ("All four screening views arrive", "Confirm the PACS routing rule sends the whole study after it closes"),
    "processing": ("Image type is For Presentation", "Change the PACS routing filter to the For Presentation series"),
    "syntax": ("Transfer syntax is accepted", "Set the sending node to lossless or uncompressed transfer syntax"),
    "order": ("HL7 order matches the images", "Map the accession number to OBR-18 in the interface engine"),
    "ae": ("DICOM routing reaches the gateway", "Set the called AE title on the PACS send node to AIGW01"),
    "uplink": ("Uplink carries peak study volume", "Raise the uplink or set a site quality-of-service reservation"),
    "tls": ("Encrypted connection verifies", "Install the site proxy's issuing certificate on the gateway"),
    "residency": ("Images stay in the required region", "Move the site's tenant to the EU region before go-live"),
}


def required_mbps(site: dict) -> int:
    seconds = data.OPEN_HOURS * 3600
    return -(-site["studies_per_day"] * data.STUDY_MB * 8 * data.PEAK_FACTOR // seconds)


def checks(site: dict) -> list[dict]:
    study = dicom.read_study(site["study"])
    patient, accession = hl7.order_keys(site["order"])
    found = {
        "views": dicom.check_views(study),
        "processing": dicom.check_image_type(study),
        "syntax": dicom.check_syntax(study),
        "order": "" if (patient, accession) == (str(study[0].PatientID), str(study[0].AccessionNumber))
        else f"Order says accession {accession}, images say {study[0].AccessionNumber}",
        "ae": "" if site["called_ae"] == data.GATEWAY_AE
        else f"PACS calls AE title {site['called_ae']}, the gateway answers to {data.GATEWAY_AE}",
        "tls": "Certificate chain does not verify from the site network" if "tls" in site["faults"] else "",
    }
    if site["model"] == "cloud":
        need = required_mbps(site)
        found["uplink"] = "" if site["uplink_mbps"] >= need else (
            f"Needs {need} Mbps at peak, site has {site['uplink_mbps']} Mbps")
        if site["region"] == "EU":
            found["residency"] = "" if site["tenant_region"] == "EU" else "EU site, but its tenant is in a US region"
    return [{"key": k, "title": PLAYBOOKS[k][0], "ok": not v, "detail": v, "fix": PLAYBOOKS[k][1] if v else ""}
            for k, v in found.items()]


def summary(site: dict) -> dict:
    blockers = [c for c in checks(site) if not c["ok"]]
    return {k: site[k] for k in ("id", "name", "region", "model", "stage", "go_live", "engineer", "hours")} | {
        "blockers": len(blockers), "verdict": "Go" if not blockers else "No-go"}


def fix(site: dict, key: str) -> None:
    if key == "uplink":
        site["uplink_mbps"] = required_mbps(site)
    if key in site["faults"]:
        site["faults"].remove(key)
    data.render(site)


def team(sites: dict) -> list[dict]:
    out = []
    for e in data.ENGINEERS:
        mine = [s for s in sites.values() if s["engineer"] == e["id"]]
        load = sum(s["hours"] for s in mine)
        out.append(e | {"load": load, "sites": len(mine), "over": load > e["hours"]})
    return out


def recurring(sites: dict) -> list[dict]:
    hits: dict[str, list[str]] = {}
    for s in sites.values():
        for c in checks(s):
            if not c["ok"]:
                hits.setdefault(c["key"], []).append(s["name"])
    return [{"title": PLAYBOOKS[k][0], "playbook": PLAYBOOKS[k][1], "sites": v}
            for k, v in sorted(hits.items(), key=lambda kv: (-len(kv[1]), kv[0]))]


def cloud_plan(site: dict) -> dict:
    """What an on-premise site still has to satisfy before it can run cloud-first."""
    need = required_mbps(site)
    eu = site["region"] == "EU"
    steps = [
        {"step": "Uplink for peak screening hours", "ready": site["uplink_mbps"] >= need,
         "note": f"Needs {need} Mbps, site has {site['uplink_mbps']} Mbps"},
        {"step": "Encrypted connection from the site", "ready": "tls" not in site["faults"],
         "note": "Gateway certificate chain verifies" if "tls" not in site["faults"] else "Certificate fails"},
        {"step": "Data region", "ready": True, "note": f"Provision the tenant in the {'EU' if eu else 'US'} region"},
        {"step": "Interfaces pass on-premise first", "ready": all(c["ok"] for c in checks(site)),
         "note": "Move only a site whose DICOM and HL7 checks already pass"},
    ]
    return {"ready": all(s["ready"] for s in steps), "steps": steps}
