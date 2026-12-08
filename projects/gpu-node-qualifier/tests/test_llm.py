from gpu_qualify import api, llm


def _f():
    return {
        "node": "n03",
        "gpu": 5,
        "class": "fallen_off_bus",
        "evidence": ["GPU5: PCIe link width x0"],
        "fix": "Reseat.",
    }


def test_model_answer_kept_when_it_cites_node_and_gpu(monkeypatch):
    monkeypatch.setattr(
        llm,
        "chat",
        lambda *a, **k: llm.Reply("n03 GPU5 lost its link; reseat it.", "fallback", "small model"),
    )
    r = api.explain(_f(), "v")
    assert r["text"].startswith("n03 GPU5") and r["source"] == "small model"


def test_model_answer_rejected_without_ids(monkeypatch):
    monkeypatch.setattr(
        llm, "chat", lambda *a, **k: llm.Reply("The card is broken.", "fallback", "small model")
    )
    r = api.explain(_f(), "v")
    assert "rejected" in r["source"] and "PCIe link width" in r["text"]


def test_no_reply_is_offline(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: None)
    assert api.explain(_f(), "v")["source"].startswith("offline")
