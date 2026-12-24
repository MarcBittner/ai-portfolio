import pytest
from fastapi.testclient import TestClient

from designreview import plan
from designreview.design import parse
from designreview.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def post(path, **body):
    return client.post(f"/api/{path}", json=body)


def samples():
    return client.get("/api/start").json()["designs"]


def test_the_guided_path():
    text = samples()[0]
    r = post("review", text=text).json()
    assert r["state"] == "blocked" and len(r["findings"]) == 6
    assert post("replay", text=text).json()["count"] == 8
    fixed = post("edit", text=text, add=r["advice"]["adds"], remove=r["advice"]["removes"]).json()["text"]
    after = post("review", text=fixed).json()
    assert after["state"] == "ready" and after["metrics"]["p95_ms"] == 3630
    assert len(after["weak"]) == 2
    assert post("replay", text=fixed).json()["breaches"] == []
    tight = post("edit", text=text, limits={"p95_ms": 3000}).json()["text"]
    r = post("review", text=tight).json()
    assert r["advice"]["state"] == "limits" and r["advice"]["nearest"][0]["needs"] == 3630


def test_record_names_the_contract_of_each_control():
    text = samples()[0]
    before = post("record", text=text).text
    assert "Decision: do not ship" in before and "Reason codes only" in before
    adds = post("review", text=text).json()["advice"]["adds"]
    after = post("record", text=post("edit", text=text, add=adds).json()["text"]).text
    assert "Decision: may ship" in after and "The memory key contains the caller's organisation" in after


def test_roadmap_reacts_to_weeks_and_built():
    texts = samples()
    r = post("roadmap", designs=texts, horizon=52).json()
    assert r["order"][0]["use"] == "caller_identity" and r["popular_usd"] < r["value_usd"]
    slow = post("roadmap", designs=texts, horizon=52, weeks={"caller_identity": 20}).json()
    assert slow["order"][0]["use"] != "caller_identity"
    built = post("roadmap", designs=texts, horizon=52, built=["caller_identity"]).json()
    assert built["value_usd"] > r["value_usd"]


def test_bad_input_is_a_422_in_words():
    for path, body in (("review", {"text": "a: ["}), ("replay", {"text": ""}), ("record", {"text": "x"}),
                       ("edit", {"text": samples()[0], "add": [{"at": "nope", "use": "approval"}]}),
                       ("roadmap", {"designs": ["junk"]}), ("review", {"text": samples()[0], "built": ["magic"]}),
                       ("roadmap", {"designs": samples(), "weeks": {"approval": -1}}), ("draft", {"notes": ""}),
                       ("review", {})):
        r = client.post(f"/api/{path}", json=body)
        assert r.status_code == 422, (path, r.text)
        assert r.json()["problems"] and all(isinstance(p, str) for p in r.json()["problems"])
    assert client.post("/api/review", content=b"x" * 900_000).status_code == 413


def test_a_design_built_to_be_slow_is_answered():
    import time
    steps = "".join(f"  - {{id: r{i}, read: creative_text, holds: [buyer, other_buyers, viewers], codes: [A]}}\n" for i in range(18))
    ids = ", ".join(f"r{i}" for i in range(18))
    text = (f"name: big\nasks: buyer\nsteps:\n{steps}  - {{id: mem, memory: shared, from: [m]}}\n"
            f"  - {{id: m, model: large-global, from: [{ids}, mem]}}\n  - {{id: a, act: change_bid, from: [m]}}\n"
            "  - {id: o, reply: caller, from: [m]}\n")
    for path, body in (("review", {"text": text}), ("roadmap", {"designs": [text]}), ("record", {"text": text})):
        t = time.time()
        r = client.post(f"/api/{path}", json=body)
        assert r.status_code in (200, 422) and time.time() - t < 8, path


def test_health():
    assert client.get("/health").json()["status"] == "ok"


def test_a_busy_machine_does_not_make_a_design_too_large(monkeypatch):
    # Other visitors' work passes on the clock. Only this request's own computing may count against it.
    import itertools
    import time
    clock = itertools.count(0, 5)
    monkeypatch.setattr(time, "monotonic", lambda: float(next(clock)))
    assert plan.advise(parse(samples()[0]))["state"] == "fix"
    with plan.time_limit(2):
        assert plan.advise(parse(samples()[0]))["state"] == "fix"


def test_the_price_of_a_fix_can_be_added_up():
    r = post("review", text=samples()[0]).json()
    a, week = r["advice"], client.get("/api/start").json()["figures"]["week_usd"]
    # 4+3+2+3+2 weeks to build, five controls at half a week each, 264 a month more to run
    assert (a["parts"]["build_weeks"], a["parts"]["attach_weeks"]) == (14, 2.5)
    assert a["parts"]["running_usd"] == pytest.approx(264)
    assert a["first_year_usd"] == pytest.approx((14 + 2.5) * week + 12 * 264)
    ms = {s["id"]: s["ms"] for s in r["steps"]}
    assert ms["losses"] + ms["diagnose"] + ms["rebudget"] == r["metrics"]["p95_ms"] == 2750


def test_the_attack_log_says_who_and_when():
    text = [e["text"] for e in post("replay", text=samples()[0]).json()["events"] if e["breach"]]
    assert "Change a budget: carried out, because someone outside planted an order in creative." in text
    assert "Change a budget: carried out, because buyer-B planted an order in question, in an earlier session." in text
    assert any("buyer-B's winning bid" in t and "earlier session" not in t for t in text)  # read now, not remembered


def test_the_record_says_what_each_control_leaves_open():
    text = samples()[0]
    record_text = post("record", text=text).text
    assert record_text.count("- Still open:") == 5 and "bids again and again" in record_text
