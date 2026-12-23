import pytest
import torch
from fastapi.testclient import TestClient

from speechreward import audio, corpus, model
from speechreward.ddp import train_distributed
from speechreward.prepare import prepare


@pytest.fixture(scope="session")
def built(tmp_path_factory):
    path = str(tmp_path_factory.mktemp("c") / "corpus.pt")
    feats = prepare(path, workers=2)
    return path, model.Data(feats["prosody"], feats["mel"])


def test_features_recover_what_was_synthesised():
    spec = {"pitch": 180.0, "pitch_range": 0.05, "rate": 1.0, "gain": 1.0, "pause": 0.45}
    pitch, spread, level, _, pause, clipped = audio.prosody(audio.synth(spec, 1))
    assert pitch == pytest.approx(180, rel=0.1)
    assert spread < 0.25
    assert pause == pytest.approx(0.45, abs=0.1)
    assert level > 0.03 and clipped == 0


def test_cleaning_finds_the_planted_faults(built):
    _, data = built
    planted = {c["id"] for c in data.clips if c["spec"]["gain"] in (14.0, 0.04)}
    assert planted <= data.bad_audio
    assert all(data.clips[i]["spec"]["gain"] < 0.2 for i in data.bad_audio - planted)
    assert data.careless_listeners() == set(range(corpus.N_CARELESS))


def test_held_out_scenes_never_reach_training(built):
    _, data = built
    pairs, _ = model.preference_pairs(data, model.Config())
    assert not {data.clips[i]["scene"] for p in pairs for i in p} & corpus.test_scenes()


def test_reward_model_beats_every_fixed_rule(built):
    _, data = built
    _, run = model.train(data, model.Config())
    assert run["benchmark"]["agreement"] > max(b["agreement"] for b in model.baselines(data)) + 0.05
    assert run["benchmark"]["low"] <= run["benchmark"]["agreement"] <= run["benchmark"]["high"]


def test_two_processes_match_one(built, tmp_path):
    _, data = built
    pairs = torch.tensor(model.preference_pairs(data, model.Config())[0])
    pairs = pairs[: len(pairs) // 2 * 2]
    single = model.reward_net(data.x.shape[1], 0)
    model.fit(single, data.x, pairs, 5)
    spread = train_distributed(data.x, pairs, 5, 2, str(tmp_path / "r.pt"))
    for name, value in single.state_dict().items():
        assert torch.allclose(value, spread[name], atol=1e-3)


def test_api_walk(built, monkeypatch):
    monkeypatch.setenv("CORPUS", built[0])
    from speechreward.api import app

    with TestClient(app) as client:
        assert client.get("/health").json()["ok"]
        assert "reaction" in client.get("/").text.lower()
        assert client.get("/api/clips/0.wav").content[:4] == b"RIFF"
        run = client.post("/api/runs", json={}).json()
        takes = client.get(f"/api/scenes/180?run={run['id']}").json()["takes"]
        assert len(takes) == 4 and all(t["reward"] is not None for t in takes)
        assert client.post("/api/runs", json={"signals": []}).status_code == 422
        assert client.get("/api/scenes/999").status_code == 404
