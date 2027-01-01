import json
from pathlib import Path

from helperpick import bill, papers

DATA = Path(bill.__file__).parent / "data"


def test_the_traps_are_in_the_papers_and_the_bill():
    by_id = {p["id"]: p["text"] for p in papers.passages()}
    assert len(papers.PAPERS) == 10 and 110 <= len(by_id) <= 130
    assert "8 percent" in by_id["RA-5"] and "12 percent" in by_id["AM2-2"] and "2027" in by_id["AM3-3"]
    rows = bill.rows()
    assert 2800 <= len(rows) <= 3400
    march = [r for r in rows if r["BillingPeriodStart"] == "2026-03-01" and r["ServiceName"] == "Virtual Machines"]
    assert sum(r["BilledCost"] for r in march) > sum(r["EffectiveCost"] for r in march) + 15000
    assert any(r["ChargeClass"] == "Correction" and r["ChargePeriodStart"].startswith("2026-08") for r in rows)
    assert {r["ChargeCategory"] for r in rows} == {"Usage", "Purchase", "Credit", "Tax"}
    assert {"warehouse-prod", "warehouses-prod"} <= {r["SubAccountName"] for r in rows}
    assert not any("managed database" in r["ServiceName"].lower() for r in rows)


def test_questions_were_written_down_with_answers():
    questions = json.loads((DATA / "questions.json").read_text())["questions"]
    expected = json.loads((DATA / "expected.json").read_text())
    assert [sum(q["group"] == g for q in questions) for g in ("contracts", "finance", "both")] == [16, 16, 16]
    assert sum("none" in e for e in expected.values()) >= 6
    assert sum(len(e["places"]) == 1 and e["places"][0].startswith("INV-") and "amount" in e for e in expected.values()) >= 4
