from sprintlab import drift, llm, retrieval, teams


def test_rerank_does_not_lower_mrr():
    assert retrieval.evaluate(True)["mrr"] >= retrieval.evaluate(False)["mrr"]


def test_known_ranks_in_answer_key():
    base = retrieval.evaluate(False)
    assert base["questions"] == 18
    assert next(r for r in base["rows"] if r["id"] == "q1")["rr"] == 0.333
    assert next(r for r in retrieval.evaluate(True)["rows"] if r["id"] == "q1")["rr"] == 1.0


def test_reciprocal_rank_absent_is_zero():
    assert retrieval.reciprocal_rank(["a", "b"], "z") == 0.0
    assert retrieval.reciprocal_rank(["a", "b"], "b") == 0.5


def test_adapt_rewrites_legacy_openai_call():
    a = drift.adapt("s4-rag")
    s3 = next(s for s in a["slides"] if s["slide"] == 3)
    assert "client.chat.completions.create(" in s3["after"] and "ChatCompletion" not in s3["after"]
    assert a["verdict"] == "rework before the lecture"
    assert [g["step"] for g in a["demo_guide"] if g["recheck"]] == [1, 2]


def test_slide_without_code_untouched():
    assert all(s["slide"] != 1 for s in drift.adapt("s4-rag")["slides"])


def test_team_verdicts():
    assert teams.review("atlas")["verdict"] == "ready"
    birch = teams.review("birch")
    assert {f["rule"] for f in birch["findings"]} == {"eval-regression", "readme-try-it", "quiet-member"}
    assert birch["verdict"] == "not ready"
    assert any(f["rule"] == "one-eval-run" for f in teams.review("cedar")["findings"])


def test_note_rejects_ungrounded_numbers():
    assert llm.grounded("Found 3 issues.", "Found 3 issues on 2 slides")
    assert not llm.grounded("Found 9 issues.", "Found 3 issues")


def test_every_team_has_real_retrieval_scores():
    for team in teams.TEAMS.values():
        assert all(0 < e["mrr"] <= e["hit_at_3"] <= 1 for e in team["evals"])
    found = [f["text"] for f in teams.review("birch")["findings"] if f["rule"] == "eval-regression"]
    assert len(found) == 1 and found[0].startswith("judge_pass")
