"""Turns the other prompt's output into the held-back bill file. Prints structure only, never content."""

import json
from collections import Counter
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "src" / "claimfix" / "data"

raw = (DATA / "held_out_raw.txt").read_text()
bills = json.loads(raw[raw.index("["):raw.rindex("]") + 1])
for bill in bills:
    assert set(bill) >= {"id", "kind", "patient", "claim", "came_back", "records", "answer"}, bill.get("id")
    assert set(bill["claim"]) >= {"bill_no", "service_date", "insurer", "member_no", "doctor_npi", "approval_no", "lines"}
    for r in bill["records"]:
        assert set(r) >= {"type", "title", "patient_id", "text"}, bill["id"]
print(len(bills), "bills", Counter((b["kind"], b["answer"]["repair"]) for b in bills))
(DATA / "bills_held_out.json").write_text(json.dumps(bills, indent=1) + "\n")
