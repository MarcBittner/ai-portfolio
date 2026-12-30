import pytest


def test_check_and_measure(client):
    f = client.get("/api/files").json()["files"][0]
    r = client.post("/api/check", json={"applicant": f["applicant"], "documents": f["documents"], "rent": f["rent"]})
    assert r.json()["verdict"] == "needs a person"
    assert client.post("/api/measure", json={"off": []}).json()["files"] == 42
    assert "guided tour" in client.get("/").text.lower()


@pytest.mark.parametrize("bad,field", [({"documents": ["x"]}, "applicant"), ({"applicant": "A"}, "documents"), ({"applicant": "A", "documents": ["x"], "rent": "1"}, "rent")])
def test_wrong_input_names_the_field(client, bad, field):
    r = client.post("/api/check", json=bad)
    assert r.status_code == 422 and r.json()["detail"].startswith(field)


def test_oversize_and_garbage_are_refused(client):
    assert client.post("/api/check", content=b"x" * 70_000).status_code == 413
    assert client.post("/api/check", content=b"[").status_code == 400
