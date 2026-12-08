from shardrouter.reshard import rehearse


def test_clean_reshard_cuts_over_after_verifying_every_shard():
    r = rehearse(2, 4)
    verify = next(s for s in r["steps"] if s["step"] == "verify")
    assert r["cutover"] and verify["ok"] and all(c["ok"] for c in verify["checks"])
    assert len(verify["checks"]) == 8


def test_lost_dual_write_is_caught_and_blocks_cutover():
    r = rehearse(2, 4, lose_write=True)
    verify = next(s for s in r["steps"] if s["step"] == "verify")
    assert not r["cutover"] and not verify["ok"] and "MISMATCH" in verify["detail"]
    assert any(not c["ok"] for c in verify["checks"])
    assert r["steps"][-1]["step"] == "cutover" and not r["steps"][-1]["ok"]


def test_plan_step_reports_rows_that_move():
    r = rehearse(2, 4)
    assert "orders moving" in r["steps"][0]["detail"]
