from mmqa import agent, evals
from mmqa.chunk import layout_chunks, naive_chunks
from mmqa.search import ids_in, norm_ids, tokens


def test_ids_normalised():
    assert norm_ids("fault e417 and HF 2210") == "fault e-417 and hf-2210"
    assert ids_in("E 417, hf-2210") == {"e-417", "hf-2210"}
    assert "e-417" in tokens("E417")


def test_layout_keeps_procedure_and_rows_whole():
    by_id = {c.id: c for c in layout_chunks()}
    proc = by_id["HPU-3.1"]
    assert "WARNING" in proc.text and "6. Restart" in proc.text and proc.warnings
    assert by_id["HPU-4.1/E-417"].text.startswith("HPU-200 fault codes.")
    assert not any(c.id.startswith("HPU-w") for c in layout_chunks())


def test_naive_splits_procedure():
    assert not any("WARNING" in c.text and "6. Restart" in c.text for c in naive_chunks())


def test_fault_code_tool_follows_reference_and_attaches_warning():
    r = agent.ask("What does E-309 mean?")
    assert not r["refused"]
    assert any("tool fault_code(E-309)" in t for t in r["trace"])
    assert "HF-2210" in r["answer"]
    assert any("release stored pressure" in w for w in r["warnings"])


def test_torque_tool():
    r = agent.ask("torque for RV-77")
    assert "35 N·m" in r["answer"]


def test_refuses_unanswerable():
    r = agent.ask("What is the warranty period?")
    assert r["refused"] and r["citations"] == []
    assert agent.ask("How much does filter element HF-2210 cost?")["refused"]


def test_validator_rejects_invented_number_and_missing_citation():
    src = layout_chunks()[:1]
    assert agent._validate("Tighten to 25 N·m [S1]", src) is None
    assert "numbers" in agent._validate("Tighten to 99 N·m [S1]", src)
    assert agent._validate("Tighten it", src) == "no citation"
    assert "not retrieved" in agent._validate("ok [S4]", src)


def test_model_answer_with_bad_number_falls_back(monkeypatch):
    from mmqa import llm

    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("Tighten to 99 N·m [S1]", "fallback", "tiny", "small model"))
    r = agent.ask("torque for RV-77", use_model=True)
    assert "35 N·m" in r["answer"] and "rejected" in r["source"]


def test_model_answer_accepted_and_labelled(monkeypatch):
    from mmqa import llm

    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("Tighten the locknut to 35 N·m [S1].", "fallback", "tiny", "small model"))
    r = agent.ask("torque for RV-77", use_model=True)
    assert r["answer"].startswith("Tighten the locknut") and "fallback: tiny" in r["source"]


def test_eval_gate_passes_and_layout_beats_naive():
    res = evals.run_all()
    assert res["gate_failures"] == []
    naive, layout = res["rows"][0], res["rows"][-1]
    assert layout["mrr"] > naive["mrr"] + 0.2 and layout["answer"] > naive["answer"]


def test_gate_catches_regression():
    row = dict(evals.run_all()["rows"][-1], mrr=0.5)
    assert any("mrr" in f for f in evals.gate(row))
