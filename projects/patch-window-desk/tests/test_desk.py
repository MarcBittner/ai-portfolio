import io
import json
from pathlib import Path

import yaml
from fastapi.testclient import TestClient

from patchdesk import alert, rules
from patchdesk.api import app, desk
from patchdesk.data import RELEASES
from patchdesk.update import template, weekly

client = TestClient(app)


def setup_function():
    desk.reset()


def test_plan_avoids_releases_and_splits_the_web_pair():
    w = client.post("/api/plan").json()["windows"]
    assert len(w) == 5 and w["web-01"] != w["web-02"]
    for when in w.values():
        for r in RELEASES:
            assert abs(int(when[-2:]) - int(r["date"][-2:])) > 1


def test_window_on_release_day_is_refused_with_the_release_name():
    r = client.post("/api/servers/web-01/window", json={"date": RELEASES[0]["date"]})
    assert r.status_code == 409 and "Website data refresh" in r.json()["detail"]
    assert client.post("/api/servers/web-01/window", json={"date": "soon"}).status_code == 422


def test_item_closes_only_after_a_scan_stops_reporting_it():
    assert client.post("/api/items/POAM-001/close").status_code == 409
    client.post("/api/plan")
    client.post("/api/servers/web-01/patched")
    client.post("/api/rescan")
    assert client.post("/api/items/POAM-001/close").status_code == 200
    r = client.post("/api/items/POAM-003/close")
    assert r.status_code == 409 and "still reports" in r.json()["detail"]


def test_image_is_held_until_the_failing_check_is_fixed():
    assert client.post("/api/image/promote").status_code == 409
    client.post("/api/image/checks")
    r = client.post("/api/image/promote")
    assert r.status_code == 409 and "R installs" in r.json()["detail"]
    client.post("/api/image/fix")
    client.post("/api/image/checks")
    assert client.post("/api/image/promote").json()["facts"]["desktops"] == 12


def test_update_rejects_invented_numbers_and_hidden_overdue():
    f = desk.facts()
    assert weekly(f, chat=lambda s, p: (template(f), "model"))["source"] == "model"
    bad = weekly(f, chat=lambda s, p: ("All 99 findings are closed.", "model"))
    assert bad["source"].startswith("Fixed template") and "99" in bad["checked"]
    quiet = weekly(f, chat=lambda s, p: ("All is well.", "model"))
    assert "overdue" in quiet["checked"]


def test_lambda_publishes_only_overdue_items(monkeypatch):
    for k in ("ITEMS_BUCKET", "ITEMS_KEY", "TOPIC_ARN"):
        monkeypatch.setenv(k, "x")
    sent = []

    class S3:
        def get_object(self, **_):
            return {"Body": io.BytesIO(json.dumps(desk.items).encode())}

    class Sns:
        def publish(self, **kw):
            sent.append(kw["Message"])

    out = alert.handler({}, None, s3=S3(), sns=Sns(), today=desk.today)
    assert out["overdue"] == len(rules.overdue(desk.items, desk.today)) > 0
    assert len(sent) == 1


def test_template_parses_and_points_at_the_handler():
    class Loader(yaml.SafeLoader):
        pass

    Loader.add_multi_constructor("!", lambda loader, suffix, node: None)
    doc = yaml.load((Path(__file__).parents[1] / "infra" / "poam-alerts.yaml").read_text(), Loader)
    assert doc["Resources"]["Function"]["Properties"]["Handler"] == "patchdesk.alert.handler"
    assert client.get("/health").status_code == 200
