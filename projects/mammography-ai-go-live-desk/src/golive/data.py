"""Invented implementation portfolio: sites, engineers, test studies, order messages and gateway logs."""
from datetime import date, timedelta

from . import dicom, hl7

ENGINEERS = [
    {"id": "e1", "name": "Dana", "base": "US", "hours": 32},
    {"id": "e2", "name": "Marcus", "base": "US", "hours": 32},
    {"id": "e3", "name": "Priya", "base": "US", "hours": 32},
    {"id": "e4", "name": "Sanne", "base": "Netherlands", "hours": 32},
    {"id": "e5", "name": "Joris", "base": "Netherlands", "hours": 32},
]

# id, name, region, model, stage, days to go-live, engineer, hours left this week, studies/day, uplink Mbps, faults
SITES = [
    ("lakeside", "Lakeside Breast Center", "US", "cloud", "Validating", 6, "e1", 14, 140, 100, ["ae", "order"]),
    ("harbor", "Harbor Imaging Group", "US", "cloud", "Installing", 12, "e1", 16, 260, 20, ["uplink"]),
    ("summit", "Summit Women's Clinic", "US", "on-premise", "Validating", 4, "e1", 12, 60, 50, ["processing"]),
    ("prairie", "Prairie Health Radiology", "US", "cloud", "Scoping", 34, "e2", 8, 90, 200, ["tls", "views"]),
    ("redwood", "Redwood Screening Network", "US", "on-premise", "Live", 0, "e2", 4, 310, 40, []),
    ("bayview", "Bayview Diagnostic", "US", "cloud", "Validating", 9, "e3", 10, 120, 100, []),
    ("noord", "Noordkust Borstcentrum", "EU", "cloud", "Installing", 15, "e4", 18, 180, 100, ["residency", "syntax"]),
    ("veluwe", "Veluwe Radiologie", "EU", "on-premise", "Validating", 8, "e4", 12, 75, 80, ["order"]),
    ("alpen", "Alpen Mammography Unit", "EU", "cloud", "Validating", 19, "e5", 9, 95, 100, []),
]

STUDY_MB = 160
PEAK_FACTOR = 3
OPEN_HOURS = 8
GATEWAY_AE = "AIGW01"

LOG_LINES = {
    "ae": "A-ASSOCIATE-RJ from gateway: reason=called-AE-title-not-recognized calledAE=AI_GATEWAY expected=AIGW01",
    "syntax": "C-STORE failed: no presentation context accepted for transfer syntax 1.2.840.10008.1.2.4.91",
    "tls": "TLS handshake failed: certificate verify failed (unable to get local issuer certificate)",
    "order": "Result held: no order found for accession {other}; images carry {accession}",
    "uplink": "Upload timed out after 600 s; queue depth 41 studies and rising",
    "views": "Study {accession} incomplete after 900 s: received 3 of 4 expected images",
}


def build() -> dict[str, dict]:
    today = date.today()
    sites = {}
    for n, (sid, name, region, model, stage, days, eng, hours, volume, uplink, faults) in enumerate(SITES):
        accession, patient = f"ACC{26000 + n * 7}", f"MRN{5100 + n}"
        sites[sid] = {
            "id": sid, "name": name, "region": region, "model": model, "stage": stage,
            "go_live": (today + timedelta(days=days)).isoformat(), "engineer": eng, "hours": hours,
            "studies_per_day": volume, "uplink_mbps": uplink, "faults": list(faults), "accession": accession,
            "patient": patient,
        }
        render(sites[sid])
    return sites


def render(site: dict) -> None:
    """Rebuild the site's test study, order message and gateway log from its open faults."""
    faults, accession, patient = site["faults"], site["accession"], site["patient"]
    ordered = accession[:-1] + "X" if "order" in faults else accession
    site["study"] = dicom.make_study(
        accession, patient,
        views=dicom.VIEWS[:3] if "views" in faults else dicom.VIEWS,
        sop_class=dicom.FOR_PROCESSING if "processing" in faults else dicom.FOR_PRESENTATION,
        **({"syntax": dicom.JPEG_2000_LOSSY} if "syntax" in faults else {}),
    )
    site["called_ae"] = "AI_GATEWAY" if "ae" in faults else GATEWAY_AE
    site["tenant_region"] = "US" if "residency" in faults else site["region"]
    site["order"] = hl7.order(ordered, patient, site["go_live"].replace("-", ""))
    lines = [
        "08:14:02 INFO  gateway started, listening on 11112",
        "08:14:05 INFO  association requested by PACS_SEND",
    ]
    lines += [f"08:{15 + i}:11 ERROR {LOG_LINES[f].format(accession=accession, other=ordered)}"
              for i, f in enumerate(f for f in faults if f in LOG_LINES)]
    if not any(f in LOG_LINES for f in faults):
        lines.append(f"08:15:40 INFO  study {accession} received 4 of 4 images, result returned in 96 s")
    site["log"] = "\n".join(lines)
