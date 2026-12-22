from fastapi.testclient import TestClient

from blocklib.api import app

client = TestClient(app)


def test_guided_path():
    client.post("/api/reset")
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200
    ask = {"ask": "A prospect asks for a 25 percent discount on an annual contract."}
    assert client.post("/api/flows/Sales/run", json=ask).status_code == 409
    assert client.post("/api/flows/Sales/publish").status_code == 409
    blocks = ["find_policy", "check_limit", "person_approval", "draft_reply"]
    assert client.put("/api/flows/Sales", json={"blocks": blocks}).status_code == 200
    assert client.post("/api/flows/Sales/publish").status_code == 200
    assert client.post("/api/flows/Sales/run", json=ask).json()["outcome"] == "held for approval"


def test_rejects_unknown_department_and_repeated_block():
    assert client.post("/api/flows/Legal/test").status_code == 422
    assert client.put("/api/flows/Sales", json={"blocks": ["find_policy", "find_policy"]}).status_code == 422
