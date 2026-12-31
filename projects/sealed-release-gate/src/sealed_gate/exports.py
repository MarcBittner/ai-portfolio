from __future__ import annotations

import csv
import hashlib
import io
import json
import zipfile

from . import data, gate

COLUMNS = (
    "POA&M ID", "Release", "Finding", "Title", "Component", "Version", "Fixed in", "Workload", "Image digest", "PAIN", "Likely exploitable", "Internet reachable",
    "In CISA KEV", "Evaluated", "Due", "Due date rule", "Status", "Deviation reason", "Deviation approved by", "Deviation until",
)


def _cell(value) -> str:
    text = str(value)
    # a spreadsheet would run a cell that starts like this as a formula
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def poam_csv(result: dict) -> str:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(COLUMNS)
    for i, f in enumerate(result["findings"] or [], 1):
        d = f["deviation"] or {}
        yes = lambda v: "yes" if v else "no"  # noqa: E731
        writer.writerow([_cell(v) for v in (
            f"POAM-{i:03d}", result["release"], f["id"], f["title"], f["component"], f["version"], f["fixed"], f["workload"], f["digest"], f"N{f['pain']}", yes(f["lev"]), yes(f["irv"]),
            yes(f["kev"]), f["evaluated"], f["due"], f["rule"], f["status"], d.get("reason", ""), d.get("approver", ""), d.get("until", ""),
        )])
    return out.getvalue()


def evidence_zip(choice: dict) -> bytes:
    result = gate.run(choice)
    files = gate.received(choice["release"], choice.get("changed"))
    files["vendor-public-key.hex"] = (gate.PUBLIC_KEY.hex() + "\n").encode()
    decision = {k: result[k] for k in ("release", "installed", "gate_day", "decision", "why", "signature", "pins", "window")}
    decision.update(customer=data.CUSTOMER, simulated="The scan and the cluster are simulated. All names are made up.", rules=[data.RULE_URL, data.NOTICE_URL, data.KEV_URL])
    files["gate-decision.json"] = (json.dumps(decision, indent=1) + "\n").encode()
    files["findings.json"] = (json.dumps(result["findings"], indent=1) + "\n").encode()
    files["upgrade-log.json"] = (json.dumps(result["upgrade"], indent=1) + "\n").encode()
    files["poam.csv"] = poam_csv(result).encode()
    files["SHA256SUMS.txt"] = "".join(f"{hashlib.sha256(v).hexdigest()}  {k}\n" for k, v in sorted(files.items())).encode()
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for name, raw in sorted(files.items()):
            z.writestr(zipfile.ZipInfo(name, date_time=(2026, 12, 31, 14, 0, 0)), raw)
    return out.getvalue()
