import pytest

from shdc import dxf, evals, generate, hydraulics, llm, parse, review
from shdc.golden import SAMPLES
from shdc.model import Design, Network, Node, Pipe


def build(**kw):
    return generate.build(generate.Params(**kw))


def test_friction_matches_hand_value():
    assert hydraulics.friction_per_ft(100, "2") == pytest.approx(0.0938, rel=0.01)
    assert hydraulics.velocity(100, "2") == pytest.approx(9.56, rel=0.01)


def test_single_head_hand_calc():
    net = Network(source="S", nodes=[Node(id="S", x=0, y=0), Node(id="H", x=10, y=0, k=5.6)], pipes=[Pipe(id="P", a="S", b="H", size="1")])
    r = hydraulics.solve(net, Design(coverage=225))
    q = r["remote_heads"][0]["flow"]
    assert q == pytest.approx(22.5, abs=0.05)
    assert r["required_psi"] == pytest.approx((22.5 / 5.6) ** 2 + hydraulics.friction_per_ft(22.5, "1") * 10, abs=0.05)


def test_samples_verdicts():
    outs = []
    for s in SAMPLES:
        net, design = generate.build(generate.Params(**parse.to_params(s["text"])["params"]))
        outs.append({c["id"] for c in hydraulics.solve(net, design)["checks"] if c["status"] == "fail"})
    assert outs == [{"velocity"}, {"supply", "velocity"}, {"coverage"}]


def test_fix_search_solves_pipe_problems_and_flags_layout_problem():
    net, design = generate.build(generate.Params(**parse.to_params(SAMPLES[1]["text"])["params"]))
    fx = review.fix_search(net, design)
    assert fx["solved"] and fx["steps"] and fx["after"]["margin_psi"] >= 0
    assert all(s["to"] > s["from"] for s in fx["steps"])
    net, design = generate.build(generate.Params(**parse.to_params(SAMPLES[2]["text"])["params"]))
    fx = review.fix_search(net, design)
    assert not fx["solved"] and fx["needs_layout_change"] and fx["steps"] == []


def test_smaller_pipe_never_lowers_required_pressure():
    a = hydraulics.solve(*build(branch_size="2", main_size="3"))["required_psi"]
    b = hydraulics.solve(*build(branch_size="1.25", main_size="3"))["required_psi"]
    assert b > a


def test_loop_and_disconnected_rejected():
    nodes = [Node(id="S", x=0, y=0), Node(id="A", x=1, y=0, k=5.6), Node(id="B", x=1, y=1, k=5.6), Node(id="C", x=9, y=9, k=5.6)]
    loop = Network(source="S", nodes=nodes[:3], pipes=[Pipe(id="1", a="S", b="A"), Pipe(id="2", a="A", b="B"), Pipe(id="3", a="B", b="S")])
    with pytest.raises(hydraulics.NetworkError, match="loop"):
        hydraulics.solve(loop, Design())
    lone = Network(source="S", nodes=nodes, pipes=[Pipe(id="1", a="S", b="A"), Pipe(id="2", a="A", b="B")])
    with pytest.raises(hydraulics.NetworkError, match="not connected"):
        hydraulics.solve(lone, Design())


def test_dxf_round_trip_and_errors():
    net, design = build(branches=3, heads_per_branch=3)
    a = hydraulics.solve(net, design)
    back = dxf.parse(dxf.export(net))
    assert len(back.pipes) == len(net.pipes) and hydraulics.solve(back, design)["required_psi"] == pytest.approx(a["required_psi"], abs=0.01)
    with pytest.raises(hydraulics.NetworkError, match="SOURCE"):
        dxf.parse(dxf.export(net).replace("SOURCE", "OTHER"))
    with pytest.raises(hydraulics.NetworkError, match="size"):
        dxf.parse(dxf.export(net).replace("PIPE-2.5", "PIPE-9"))
    with pytest.raises(hydraulics.NetworkError):
        dxf.parse("hello\nworld\n")


def test_rule_parser_words_and_defaults():
    p = parse.rules("Ordinary hazard group 1, three branch lines with four heads each")
    assert p["hazard"] == "ordinary1" and p["branches"] == 3 and p["heads_per_branch"] == 4
    d = parse.to_params("Light hazard office with 2 branch lines and 3 heads per branch")
    assert "defaults used for" in " ".join(d["notes"]) and d["source"] == "rule parser"
    with pytest.raises(ValueError):
        parse.to_params("Light hazard, 2 branch lines, 70 psi static, 80 psi residual at 500 gpm")


def _reply(text, tier="fallback"):
    return llm.Reply(text, tier, "qwen", "small model")


def test_model_parse_accepts_numbers_in_text_and_rules_win(monkeypatch):
    text = "Light hazard room with 3 branch lines, 4 heads per branch, 12 ft head spacing"
    monkeypatch.setattr(llm, "chat", lambda *a, **k: _reply('{"hazard":"light","branches":4,"heads_per_branch":4,"line_spacing":12,"main_size":"9"}'))
    d = parse.to_params(text, use_model=True)
    assert d["params"]["branches"] == 3
    assert d["params"]["line_spacing"] == 12
    assert d["params"]["main_size"] != "9"
    assert any("rule value is kept" in n for n in d["notes"]) and "model" in d["source"]


def test_model_parse_unavailable_falls_back(monkeypatch):
    def boom(*a, **k):
        raise llm.Unavailable("rate limited")

    monkeypatch.setattr(llm, "chat", boom)
    d = parse.to_params(SAMPLES[0]["text"], use_model=True)
    assert d["source"] == "rule parser" and any("model not used" in n for n in d["notes"])


def test_review_wording_rejects_invented_numbers(monkeypatch):
    net, design = generate.build(generate.Params(**parse.to_params(SAMPLES[1]["text"])["params"]))
    fx = review.fix_search(net, design)
    args = (fx["after"], design, fx["steps"], fx["solved"], True)
    monkeypatch.setattr(llm, "chat", lambda *a, **k: _reply("The riser needs 999 psi."))
    out = review.word_review(*args)
    assert "rejected" in out["notes"][0] and out["source"].startswith("template")
    good = f"The riser needs {fx['after']['required_psi']} psi and the supply gives {fx['after']['available_psi']} psi."
    monkeypatch.setattr(llm, "chat", lambda *a, **k: _reply(good))
    out = review.word_review(*args)
    assert out["text"] == good and out["source"].startswith("model")


def test_eval_gate_passes():
    assert evals.run_all()["gate_failures"] == []


def test_eval_detects_a_broken_parser(monkeypatch):
    monkeypatch.setattr(parse, "rules", lambda text: {})
    assert any("parser accuracy" in f for f in evals.run_all()["gate_failures"])


def test_gateway_retries_one_retryable_429(monkeypatch):
    import io
    import json as _json
    import urllib.error

    calls = []

    class Resp:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return _json.dumps({"choices": [{"message": {"content": "ok"}}], "x_tier": "fallback", "model": "m", "x_label": "l"}).encode()

    def fake(req, timeout):
        calls.append(1)
        if len(calls) == 1:
            raise urllib.error.HTTPError("u", 429, "busy", {"Retry-After": "0"}, io.BytesIO(b'{"error":{"retryable": true}}'))
        return Resp()

    monkeypatch.setenv("LLM_GATEWAY_URL", "http://gw")
    monkeypatch.setattr("urllib.request.urlopen", fake)
    assert llm.chat("s", "p").text == "ok" and len(calls) == 2
