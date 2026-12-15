from conftest import who
from luthordesk import audit


def test_chain_verifies_and_detects_edit_and_reorder():
    chain: list[dict] = []
    for i in range(4):
        audit.append(chain, "a", "compliance", "act", f"detail {i}")
    assert audit.verify(chain) == {"ok": True, "bad_seq": None}
    chain[2]["detail"] = "changed"
    assert audit.verify(chain) == {"ok": False, "bad_seq": 3}
    swapped = [chain[1], chain[0]]
    assert audit.verify(swapped)["ok"] is False


def test_csv_round_trip_and_cell_guard():
    chain: list[dict] = []
    audit.append(chain, "a", "marketing", "submitted", "=SUM(1,1) is not a formula here")
    audit.append(chain, "a", "marketing", "note", "plain, with \"quotes\" and a comma")
    text = audit.to_csv("A-1", chain)
    assert "'=SUM" in text
    ok = audit.verify_csv(text)
    assert ok["ok"] and ok["events"] == 2 and ok["head"] == chain[-1]["hash"] and ok["asset_id"] == "A-1"


def test_csv_edit_is_pinpointed():
    chain: list[dict] = []
    for i in range(3):
        audit.append(chain, "a", "legal", "act", f"detail {i}")
    text = audit.to_csv("A-1", chain).replace("detail 1", "detail X")
    bad = audit.verify_csv(text)
    assert bad["ok"] is False and bad["bad_seq"] == 2
    assert audit.verify_csv("not,an,export\n1,2,3\n")["ok"] is False
    assert audit.verify_csv("")["ok"] is False


def test_pdf_is_well_formed_and_paginates():
    lines = [f"line {i} " + "x" * 40 for i in range(150)]
    pdf = audit.to_pdf(lines)
    assert pdf.startswith(b"%PDF-1.4") and pdf.rstrip().endswith(b"%%EOF")
    assert pdf.count(b"/Type /Page ") == 3
    start = int(pdf.split(b"startxref\n")[1].split()[0])
    assert pdf[start:start + 4] == b"xref"


def test_exam_record_exports_and_verifies(client):
    client.post("/api/assets/A-101/claims/0/apply", json={"source": "P-1", **who()})
    csv_text = client.get("/api/assets/A-101/export.csv")
    assert csv_text.status_code == 200 and "A-101-audit.csv" in csv_text.headers["content-disposition"]
    result = client.post("/api/verify", json={"csv": csv_text.text}).json()
    assert result["ok"] and result["matches_live"] is True and result["events"] == len(client.get("/api/assets/A-101").json()["audit"])
    pdf = client.get("/api/assets/A-101/export.pdf")
    assert pdf.content[:5] == b"%PDF-" and b"A-101" in pdf.content and b"intact" in pdf.content


def test_exported_file_cut_short_is_caught(client):
    client.post("/api/assets/A-101/claims/0/apply", json={"source": "P-1", **who()})
    lines = client.get("/api/assets/A-101/export.csv").text.splitlines()
    cut = "\n".join(lines[:-1]) + "\n"
    r = client.post("/api/verify", json={"csv": cut}).json()
    assert r["ok"] is True and r["matches_live"] is False and "cut short" in r["problem"]


def test_tamper_breaks_chain_everywhere(client):
    assert client.get("/api/assets/A-102/verify").json()["ok"] is True
    broken = client.post("/api/assets/A-102/tamper").json()
    assert broken["ok"] is False and broken["bad_seq"] == 2
    view = client.get("/api/assets/A-102").json()
    assert view["audit_check"]["ok"] is False
    assert b"BROKEN at event 2" in client.get("/api/assets/A-102/export.pdf").content


def test_audit_records_who_did_what_in_order(client):
    client.post("/api/assets/A-104/claims/0/escalate", json={"reason": "Promised return in a public post.", **who()})
    actions = [e["action"] for e in client.get("/api/assets/A-104").json()["audit"]]
    assert actions[0] == "submitted" and actions.count("flagged") == 2 and actions[-1] == "escalated to legal"
