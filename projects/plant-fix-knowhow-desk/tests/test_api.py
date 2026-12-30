from fastapi.testclient import TestClient

from fixdesk.api import app

client = TestClient(app)
NEW = {"id": "NEW-1", "machine": "labeler", "symptom": "Scanner rejects the barcode", "fix": "Cleaned the print head"}


def test_a_saved_note_is_found_by_the_next_search_and_by_nobody_else():
    ask = {"machine": "labeler", "symptom": "barcode rejected"}
    assert client.post("/api/search", json={**ask, "added": [NEW]}).json()["hits"][0]["id"] == "NEW-1"
    assert client.post("/api/search", json=ask).json()["hits"] == []


def test_wrong_input_names_the_field():
    r = client.post("/api/search", json={"machine": "labeler", "symptom": ""})
    assert r.status_code == 422 and r.json()["detail"][0]["loc"][-1] == "symptom"
    assert client.post("/api/import", json={"csv": "a,b\n1,2"}).json()["detail"].startswith("csv:")


def test_page_and_health():
    assert "Line Fix Desk" in client.get("/").text
    assert client.get("/health").json() == {"ok": True}
