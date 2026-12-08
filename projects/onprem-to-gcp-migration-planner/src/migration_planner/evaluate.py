"""Per-class score of the note reader on labelled notes. Offline by default; --llm adds the model."""

from __future__ import annotations

import sys
from typing import Any

from . import notes

# Includes negations and paraphrases the keyword rules are expected to miss.
CASES: list[tuple[str, set[str]]] = [
    ("The app points at 192.168.4.20 for the cache.", {"hardcoded_ip"}),
    ("There is a hard-coded IP in the cron script.", {"hardcoded_ip"}),
    ("The printer address is typed straight into the source code.", {"hardcoded_ip"}),
    ("We removed the hard-coded IP last spring.", set()),
    ("Licensing needs a dongle in the back of the host.", {"hardware_tie"}),
    ("It talks to the weighbridge over a serial port.", {"hardware_tie"}),
    ("A physical card in the server signs the invoices.", {"hardware_tie"}),
    ("Discovery uses multicast.", {"l2_dependency"}),
    ("Clients find it with a broadcast packet.", {"l2_dependency"}),
    ("Scanners only work when they sit on the same network segment.", {"l2_dependency"}),
    ("Reports are written to an NFS mount.", {"shared_storage"}),
    ("Three servers read the same shared folder.", {"shared_storage"}),
    ("Both nodes save uploads into one directory they mount together.", {"shared_storage"}),
    ("We no longer use the NFS mount.", set()),
    ("Billing calls a UDF inside MySQL.", {"db_extension"}),
    ("The database loads a C library a contractor wrote.", {"db_extension"}),
    ("The bank has our IP on their allow-list.", {"ip_allowlist"}),
    ("Carriers only accept calls from our current public address.", {"ip_allowlist"}),
    ("Sessions are stored in local memory.", {"session_state"}),
    ("If the node restarts everyone has to log in again.", {"session_state"}),
    ("Someone rotates the certificate by hand.", {"manual_step"}),
    ("Every month Ana clicks through the export screen to send the file.", {"manual_step"}),
    ("Nobody knows why this box exists.", {"unknown_owner"}),
    ("The person who built it left in 2019.", {"unknown_owner"}),
    ("Plain nginx serving static files.", set()),
    ("Postgres with nightly dumps to object storage.", set()),
    ("Runs in Docker already, config comes from environment variables.", set()),
    ("Owned by the platform team, deploys from CI.", set()),
    ("Listens on port 8080 behind the load balancer.", set()),
    ("Version 10.2 of the vendor agent is installed.", set()),
]


def run(use_llm: bool = False) -> dict[str, Any]:
    per = {k: {"tp": 0, "fp": 0, "fn": 0} for k in notes.FLAGS}
    for text, want in CASES:
        got = {f["flag"] for f in notes.read(text, use_llm, "eval")["flags"]}
        for k, c in per.items():
            c["tp"] += k in got and k in want
            c["fp"] += k in got and k not in want
            c["fn"] += k not in got and k in want
    for c in per.values():
        c["precision"] = round(c["tp"] / (c["tp"] + c["fp"]), 2) if c["tp"] + c["fp"] else 1.0
        c["recall"] = round(c["tp"] / (c["tp"] + c["fn"]), 2) if c["tp"] + c["fn"] else 1.0
    tp, fp, fn = (sum(c[k] for c in per.values()) for k in ("tp", "fp", "fn"))
    precision, recall = round(tp / max(1, tp + fp), 2), round(tp / max(1, tp + fn), 2)
    return {"cases": len(CASES), "per_class": per, "precision": precision, "recall": recall,
            "gate": {"precision": 0.9, "recall": 0.55}, "passed": precision >= 0.9 and recall >= 0.55}


if __name__ == "__main__":
    r = run("--llm" in sys.argv)
    for k, c in r["per_class"].items():
        print(f"{k:16} precision {c['precision']:.2f} recall {c['recall']:.2f}")
    print(f"overall precision {r['precision']} recall {r['recall']} passed={r['passed']}")
    sys.exit(0 if r["passed"] else 1)
