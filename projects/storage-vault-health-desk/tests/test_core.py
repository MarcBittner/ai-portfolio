from vaulthealth import brief, detect, evaluate, fleet, llm, plan


def kinds(f):
    return {(a["kind"], a["subject"]) for a in detect.alerts(f)}


def test_rack_loss_with_misplaced_vault_is_critical():
    got = kinds(fleet.scenario("rack-power"))
    assert ("domain_down", "rack-03") in got
    assert ("durability_critical", "vault-07") in got
    assert ("placement_violation", "vault-07") in got


def test_drive_batch_and_quiet_week():
    got = {k for k, _ in kinds(fleet.scenario("drive-batch"))}
    assert {"durability_at_risk", "correlated_batch"} <= got
    assert kinds(fleet.scenario("quiet-week")) == set()


def test_reboot_gate():
    f = fleet.scenario("rack-power")
    assert plan.check(f, plan.pending(f))["blocked"]
    wave = plan.next_wave(f)
    assert wave and not plan.check(f, wave)["blocked"]
    assert plan.waves_needed(f)["waves"] > 1


def test_bad_briefs_are_rejected_and_rules_brief_passes():
    alerts = detect.alerts(fleet.scenario("rack-power"))
    for text in evaluate.BAD_BRIEFS.values():
        assert brief.validate(text, alerts)
    assert brief.validate(brief.rules_brief(alerts), alerts) == []


def test_line_of_bare_ids_is_rejected():
    alerts = detect.alerts(fleet.scenario("rack-power"))
    text = ("Likely cause: E1, E2.\n"
            "Next actions: restore the rack before anything else [E1]")
    assert "'Likely cause' line has no sentence" in brief.validate(text, alerts)


def test_tidy_cleans_small_model_output():
    raw = "Likely cause: E2 (ticket) batch fails 3. 6x [E2]\n\nNext actions: replace it [E2]"
    assert brief.tidy(raw) == "Likely cause: batch fails 3.6x [E2]\nNext actions: replace it [E2]"


def test_ungrounded_model_reply_falls_back(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("All 999 fine [E1]", "free", "m"))
    out = brief.incident(detect.alerts(fleet.scenario("rack-power")), True, "")
    assert out["rejected"] and out["source"].startswith("offline rules")


def test_no_incident_without_a_page():
    assert not brief.incident([], True, "")["declared"]


def test_eval_gate():
    assert evaluate.run()["passed"]
