import json
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from helpers import lab_input

from twotunnel.main import app

client = TestClient(app)


def post(path, body, want=200):
    r = client.post(f"/api/{path}", json=body)
    assert r.status_code == want, r.text[:300]
    return r


def test_guided_path_through_the_api():
    s = client.get("/api/sample").json()
    first = post("check", s).json()
    assert first["tunnels"]["outer"]["up"] and first["tunnels"]["inner"]["up"]
    assert not first["tunnels"]["outer"]["approved"] and first["tunnels"]["inner"]["approved"]
    assert sum(r["status"] == "fail" for r in first["rules"]) == 7
    assert first["cold"]["B"]["tunnels"] == {"outer": False, "inner": False}
    orders = post("plan", s).json()["orders"]
    assert post("walk", {"solution": s, "order": orders["far"]}).json()["steps"][-1]["travel"]
    done = post("walk", {"solution": s, "order": orders["safe"]}).json()
    s["boxes"] = done["boxes"]
    last = post("check", s).json()
    assert all(r["status"] == "pass" for r in last["rules"])
    assert last["cold"]["B"]["tunnels"] == {"outer": True, "inner": True}
    assert post("plan", s).json()["orders"]["safe"] == []


def test_typed_commands_show_what_they_drop():
    body = {"solution": lab_input(), "box": "A-outer", "commands": "crypto ikev2 policy OUTER\nno proposal LEGACY"}
    out = post("commands", body).json()
    assert out["tunnels"] == {"outer": False, "inner": False} and "No IKE proposal" in out["dropped"]["outer"][0]
    body["commands"] = "nonsense"
    assert "section" in post("commands", body, 422).json()["detail"]


def test_report_is_a_pdf_with_and_without_a_plan():
    s = lab_input()
    s["sites"] = ["Ridgé 中", "Harbor"]
    order = post("plan", s).json()["orders"]["safe"]
    for o in (order, []):
        r = post("report", {"solution": s, "order": o})
        assert r.content.startswith(b"%PDF") and len(r.content) > 5000


@pytest.mark.parametrize("edit, word", [
    (lambda s: s["boxes"]["A-outer"].update(config="hello"), "Ridge outer gateway"),
    (lambda s: s.update(as_of="yesterday"), "date"),
    (lambda s: s["boxes"].pop("A-outer"), "boxes"),
    (lambda s: s["limits"].update(black_mtu=5), "black_mtu"),
    (lambda s: s.update(crls="-----BEGIN X509 CRL-----\nxx\n-----END X509 CRL-----"), "CRL"),
])
def test_wrong_input_gets_a_plain_answer(edit, word):
    s = lab_input()
    edit(s)
    for path in ("check", "plan"):
        r = post(path, s, 422).json()
        assert isinstance(r["detail"], str) and word in r["detail"] and len(r["detail"]) < 300


def test_too_large_and_unsized_requests_are_refused():
    assert client.post("/api/check", content=b"x" * 1_000_001).status_code == 413
    assert client.post("/api/check", content=iter([b"{}"])).status_code == 411


def test_two_visitors_do_not_see_each_other():
    mine, yours = lab_input(), lab_input()
    yours["boxes"]["A-outer"]["config"] = yours["boxes"]["A-outer"]["config"].replace(" group 14", " group 5")

    def ask(s):
        return json.dumps(post("check", s).json()["tunnels"])

    with ThreadPoolExecutor(8) as pool:
        got = list(pool.map(ask, [mine, yours] * 10))
    assert set(got[::2]) != set(got[1::2]) and len(set(got[::2])) == len(set(got[1::2])) == 1


def test_a_long_access_list_does_not_stall_the_planner(monkeypatch):
    monkeypatch.setattr("twotunnel.plan.MAX_SECONDS", 0.5)
    s = lab_input()
    many = "".join(f" permit tcp any any eq {n}\n" for n in range(1000, 3500))
    c = s["boxes"]["B-outer"]["config"]
    s["boxes"]["B-outer"]["config"] = c.replace(" permit tcp any any eq 22\n", many)
    assert any("40 steps" in m for m in post("plan", s).json()["manual"])
