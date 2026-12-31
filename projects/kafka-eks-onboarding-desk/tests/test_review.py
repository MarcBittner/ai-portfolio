import yaml
from fastapi.testclient import TestClient

from topicdesk.api import app

client = TestClient(app)


def sample(name):
    return client.get("/api/samples").json()["samples"][name]["request"]


def review(req):
    r = client.post("/api/review", json=req)
    assert r.status_code == 200, r.text
    return r.json()


def failed(out):
    return {c["id"] for c in out["checks"] if not c["ok"]}


def test_risky_request_is_held_and_the_fixed_one_passes():
    out = review(sample("orders"))
    assert not out["ready"]
    assert {"replicas", "isr", "partitions", "iam"} <= failed(out)
    again = review(out["fixed"])
    assert again["ready"], failed(again)


def test_clean_request_is_ready():
    assert review(sample("billing"))["ready"]


def test_retention_that_fills_the_disks_is_shortened():
    out = review(sample("clickstream"))
    assert "disk" in failed(out)
    assert out["fixed"]["retention_hours"] < sample("clickstream")["retention_hours"]
    assert "disk" not in failed(review(out["fixed"]))


def test_cost_lines_add_up_and_follow_retention():
    req = sample("billing")
    cost = review(req)["cost"]
    assert cost["total"] == round(sum(line["usd"] for line in cost["lines"]), 2)
    assert review(req | {"retention_hours": req["retention_hours"] * 2})["cost"]["total"] > cost["total"]


def test_files_are_valid_and_scoped_to_the_topic():
    req = review(sample("orders"))["fixed"]
    files = review(req)["files"]
    assert f'name               = "{req["topic"]}"' in files["topic.tf"]
    assert f'partitions         = {req["partitions"]}' in files["topic.tf"]
    assert "kafka-cluster:*" not in files["iam.tf"]
    for name in ("namespace.yaml", "alerts.yaml", "platform-request.yml"):
        assert all(list(yaml.safe_load_all(files[name])))


def test_wrong_input_names_the_field():
    r = client.post("/api/review", json=sample("billing") | {"partitions": 0})
    assert r.status_code == 422 and "partitions" in r.json()["detail"]


def test_text_in_a_name_cannot_break_out_of_the_files():
    out = review(sample("billing") | {"team": 'a"\n}', "topic": 'x"\nkind: Pod'})
    assert "names" in failed(out)
    assert out["files"] == {}


def test_pages():
    assert client.get("/health").json() == {"ok": True}
    assert "made up" in client.get("/").text
