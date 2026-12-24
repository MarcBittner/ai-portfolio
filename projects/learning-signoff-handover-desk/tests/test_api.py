from fastapi.testclient import TestClient

from signoffdesk.main import app

client = TestClient(app)


def sample():
    return client.get("/api/sample").json()


def board(rows, **settings):
    r = client.post("/api/board", json={"rows": rows, "settings": settings})
    assert r.status_code == 200, r.text
    return r.json()


def record(rows, work_id, flags):
    return client.post("/api/record", json={"rows": rows, "settings": {}, "work_id": work_id, "flags": flags})


def read(work_id):
    s = sample()
    stage = next(r["stage"] for r in s["rows"] if r["work_id"] == work_id)
    return client.post("/api/read", json={"text": s["documents"][work_id], "stage": stage}).json()


def state(b, group, stage):
    return b["cells"][group][stage]["state"]


def test_the_guided_path_failure_then_recovery():
    s = sample()
    b = board(s["rows"])
    assert state(b, "Frontline safety", "design") == "solo"
    assert state(b, "Systems training", "design") == "hold"
    assert b["plan"]["waiting"] == []

    first, second = s["guide"]["sample_piece"], s["guide"]["recovery_piece"]
    assert first in {r["work_id"] for r in b["plan"]["reads"]}
    flags = sorted({f["criterion"] for f in read(first)["findings"]})
    fell = record(s["rows"], first, flags).json()
    assert state(fell["board"], "Frontline safety", "design") == "hold"
    assert fell["outcome"]["critical_missed"] and fell["changes"]
    assert len(fell["board"]["plan"]["waiting"]) > 0

    flags = sorted({f["criterion"] for f in read(second)["findings"]})
    back = record(fell["rows"], second, flags).json()
    assert state(back["board"], "Systems training", "design") == "solo"
    assert back["outcome"]["missed"] == []
    assert len(back["board"]["plan"]["waiting"]) < len(fell["board"]["plan"]["waiting"])


def test_every_sample_document_belongs_to_a_piece_and_is_readable_by_the_rules():
    s = sample()
    due = {r["work_id"] for r in s["rows"] if r["status"] == "due"}
    assert set(s["documents"]) <= due
    for work_id in s["documents"]:
        assert read(work_id)["source"] == "rules"


def test_log_round_trip_and_line_numbered_errors():
    rows = sample()["rows"]
    text = client.post("/api/export", json={"rows": rows, "settings": {}}).text
    assert client.post("/api/import", json={"csv": text}).json()["rows"] == rows

    lines = text.splitlines()
    lines[2] = lines[2].replace(lines[2].split(",")[3], "dezign")
    r = client.post("/api/import", json={"csv": "\n".join(lines)})
    assert r.status_code == 422 and "Line 3" in r.json()["detail"][0]
    for bad in ["", "a,b\n1,2", lines[0], lines[0] + "\n" + lines[1] + "\n" + lines[1]]:
        assert client.post("/api/import", json={"csv": bad}).status_code == 422


def test_practice_result_moves_an_unproven_lead():
    s = sample()
    p = client.post("/api/practice", json={"rows": s["rows"], "settings": {}, "group": "Sales academy",
                                           "stage": "evaluation"}).json()
    assert state(board(s["rows"]), "Sales academy", "evaluation") == "unproven"
    r = client.post("/api/practice/record", json={"rows": s["rows"], "settings": {}, "group": "Sales academy",
                                                  "stage": "evaluation", "caught": p["key"], "key": p["key"]}).json()
    assert state(r["board"], "Sales academy", "evaluation") == "solo"


def test_wrong_input_is_refused_in_plain_words():
    s = sample()
    piece = s["guide"]["sample_piece"]
    once = record(s["rows"], piece, []).json()["rows"]
    assert record(once, piece, []).status_code == 409
    assert record(s["rows"], piece, ["nonsense"]).status_code == 422
    assert client.post("/api/board", json={"rows": s["rows"], "settings": {"hours": 2, "coaching_hours": 5}}
                       ).status_code == 422
    assert client.post("/api/read", json={"text": "  ", "stage": "design"}).status_code == 422
    assert client.post("/api/read", content=b"x" * 2_000_000).status_code == 413
    assert board([])["groups"] == []


def test_visitors_do_not_share_state():
    s = sample()
    record(s["rows"], s["guide"]["sample_piece"], ["tested"])
    assert sample()["rows"] == s["rows"]
    assert client.get("/health").status_code == 200
