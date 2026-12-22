import importlib.util
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from claimdrift.api import app
from claimdrift.data import batch
from claimdrift.store import Desk, Refused

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def desk():
    return Desk()


def test_each_month_gets_its_own_finding(desk):
    causes = {m: desk.review(m)["cause"] for m in desk.serving}
    assert causes == {"2026-07": "healthy", "2026-08": "watch", "2026-09": "feed", "2026-10": "retrain", "2026-11": "rollback"}


def test_retraining_on_a_broken_feed_is_refused_and_logged(desk):
    with pytest.raises(Refused):
        desk.act("2026-09", "retrain", "ana")
    assert "refused" in desk.log[-1]["what"]


def test_repair_and_rollback_bring_the_model_back_inside_limits(desk):
    assert desk.act("2026-09", "repair_feed", "ana")["cause"] == "healthy"
    after = desk.act("2026-11", "rollback", "ana")
    assert (after["version"], after["cause"]) == ("1.0", "healthy")


def test_evidence_keeps_the_original_finding(desk):
    desk.act("2026-11", "rollback", "ana")
    pack = desk.evidence_pack("2026-11")
    assert "Finding: Bad model release" in pack and "Version when found: 1.1" in pack and "Serving now: 1.0" in pack


def test_challenger_needs_a_second_person(desk):
    result = desk.act("2026-10", "retrain", "ana")
    assert result["challenger"]["candidate"]["auc"] > result["challenger"]["current"]["auc"]
    with pytest.raises(Refused):
        desk.approve("2026-10", "Ana")
    assert desk.approve("2026-10", "raj")["version"] == "1.2"
    assert "approved version 1.2" in desk.evidence_pack("2026-10")


def test_api():
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    assert len(client.get("/api/overview").json()["months"]) == 5
    assert client.post("/api/months/2026-09/act", json={"action": "repair_feed", "who": " "}).status_code == 409
    assert client.get("/api/months/1999-01/evidence").status_code == 404


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "sagemaker" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_sagemaker_entry_points(tmp_path, monkeypatch):
    rows = batch("2026-06")
    (tmp_path / "claims.json").write_text(json.dumps(rows))
    monkeypatch.setenv("SM_CHANNEL_TRAIN", str(tmp_path))
    monkeypatch.setenv("SM_MODEL_DIR", str(tmp_path))
    load("train").main()
    serve = load("inference")
    out = serve.predict_fn(serve.input_fn(json.dumps(rows[:3])), serve.model_fn(tmp_path))
    assert len(out) == 3 and all(0 <= r["denial_risk"] <= 1 for r in out)
