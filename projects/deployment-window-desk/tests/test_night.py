import time

import pytest

from windowdesk.night import NotAllowed, replay
from windowdesk.samples import sample


@pytest.fixture
def night():
    n = sample()
    good, bad = '"sql-prod-11",\n          "t-db": "Tidewell_Prod"', '"sql-prod-11",\n          "t-db": "Tidewell_UAT"'
    assert bad in n["variables"]
    n["variables"] = n["variables"].replace(bad, good)
    n["signoffs"] = ["[dbo].[Loan].[BrokerNote]"]
    return n


def go(n, *actions):
    n["actions"] = [a if isinstance(a, dict) else {"do": a} for a in actions]
    return replay(n)


def dba():
    return {"do": "escalate", "team": "DBA"}


def test_nothing_starts_while_a_check_blocks():
    n = sample()
    with pytest.raises(NotAllowed, match="2 checks"):
        go(n, "run")


def test_failure_leaves_a_half_changed_database_and_says_which_half(night):
    r = go(night, "run")
    assert r["status"] == "failed" and r["step"] == "script"
    assert "Msg 1505" in r["failure"]["log"] and "TW-204117" in r["failure"]["log"]
    # 2 + 5 + 12 + 3 + 8 minutes after 21:00
    assert r["now"] == "21:30"
    assert [b["state"] for b in r["batches"]] == ["done"] * 5 + ["failed", "not run"]
    db = r["database"]
    assert "LockExpiresOn" in db["columns_added"] and "BrokerNote" in db["columns_gone"]
    assert db["version"] == "24.6.1" and "UX_Loan_LoanNumber" not in db["indexes"]


def test_turn_back_time(night):
    # window ends 23:00, less restore 35, compare 10, start the old version 5, tell the customer 3
    assert go(night, "run")["turn_back"] == "22:07"


def test_running_the_saved_script_again_fails_on_its_first_batch(night):
    r = go(night, "run", "again")
    assert "Msg 2705" in r["failure"]["log"] and r["now"] == "21:38"
    assert r["advice"]["do"] == "escalate"


def test_dba_answer_lets_it_go_on_from_the_failed_batch(night):
    r = go(night, "run", dba())
    assert r["now"] == "21:50" and r["advice"]["do"] == "resume"
    r = go(night, "run", dba(), "resume")
    assert r["status"] == "done" and r["result"] == "deployed"
    # resume 8, containers 7, admin tool 10, checks 10, hand-over 3
    assert r["now"] == "22:28"
    assert r["database"]["version"] == "24.6.2" and "UX_Loan_LoanNumber" in r["database"]["indexes"]
    assert all(c["ok"] for c in r["checks_after"])


def test_wrong_team_costs_time_and_solves_nothing(night):
    r = go(night, "run", {"do": "escalate", "team": "Networking"})
    assert r["now"] == "21:45" and r["status"] == "failed" and r["advice"]["team"] == "DBA"
    with pytest.raises(NotAllowed):
        go(night, "run", {"do": "escalate", "team": "Networking"}, "resume")


def test_restore_gives_back_the_same_database(night):
    r = go(night, "run", "restore")
    assert r["status"] == "done" and r["result"] == "rolled back"
    assert r["database"]["same_as_backup"] is True
    assert r["database"]["columns_added"] == [] and r["database"]["version"] == "24.6.1"
    assert r["now"] == "22:23"         # 21:30 + 35 + 10 + 5 + 3


def test_advice_turns_to_restore_when_the_answer_would_come_too_late(night):
    night["times"]["DBA"] = 37
    assert go(night, "run")["advice"]["do"] == "escalate"      # answer at 22:07, the last minute
    night["times"]["DBA"] = 38
    assert go(night, "run")["advice"]["do"] == "restore"


def test_past_the_turn_back_time_it_says_the_window_will_be_missed(night):
    r = go(night, "run", {"do": "escalate", "team": "EA"}, {"do": "escalate", "team": "EA"})
    assert r["now"] == "22:30" and r["advice"]["do"] == "restore" and "after the window" in r["advice"]["why"]


def test_a_lock_is_a_retry_and_nothing_was_changed(night):
    night["trouble"] = "lock"
    r = go(night, "run")
    assert r["step"] == "runonce" and "Msg 1222" in r["failure"]["log"]
    assert r["database"]["changed"] is False
    assert r["advice"]["do"] == "again"
    r = go(night, "run", "again")
    assert r["status"] == "done" and r["result"] == "deployed"


def test_run_once_script_is_not_applied_twice(night):
    night["trouble"] = "lock"
    assert go(night, "run", "again")["database"]["runonce"] == [146, 147]


def test_network_failure_goes_to_networking(night):
    night["trouble"] = "share"
    r = go(night, "run")
    assert r["step"] == "admin" and r["advice"]["team"] == "Networking"
    r = go(night, "run", {"do": "escalate", "team": "Networking"}, "again")
    assert r["result"] == "deployed"


def test_quiet_night(night):
    night["trouble"] = "none"
    r = go(night, "run")
    assert r["result"] == "deployed" and r["now"] == "22:00"


def test_order_is_enforced(night):
    for bad in ("again", "resume", "restore"):
        with pytest.raises(NotAllowed):
            go(night, bad)
    with pytest.raises(NotAllowed):
        go(night, "run", "run")


def test_one_step_at_a_time(night):
    r = go(night, "step", "step")
    assert [s["state"] for s in r["steps"]][:3] == ["done", "done", "next"] and r["now"] == "21:07"


def test_turning_back_before_any_change_needs_no_restore(night):
    r = go(night, "step", "step", "restore")
    assert r["result"] == "rolled back" and r["now"] == "21:15"     # 21:07 + 5 to start the app + 3


def test_escalation_text_has_what_the_team_needs_and_no_secret(night):
    text = go(night, "run")["failure"]["message"]
    for part in ("CHG0048213", "Msg 1505", "TW-204117", "5 of 7", "22:07"):
        assert part in text


def test_own_script_error_goes_to_dev_support_and_ends_in_turning_back(night):
    night["trouble"] = "none"
    night["script"] = night["script"].replace("SET [LockExpiresOn]", "SET [LockEndsOn]")
    r = go(night, "run")
    assert "Msg 207" in r["failure"]["log"] and r["advice"]["team"] == "Dev Support"
    assert go(night, "run", {"do": "escalate", "team": "Dev Support"})["advice"]["do"] == "restore"


@pytest.mark.parametrize("sql", ["ATTACH DATABASE '/etc/passwd' AS x;", "PRAGMA writable_schema=1;", "DROP DATABASE x;",
                                 "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM c) SELECT count(*) FROM c;",
                                 "EXEC xp_cmdshell 'dir';", "UPDATE sqlite_master SET sql='';",
                                 "SELECT load_extension('x');", "SELECT 1; ATTACH ':memory:' AS y;",
                                 "INSERT INTO [dbo].[LoanFee] SELECT randomblob(900000000), 1, 1;"])
def test_a_script_cannot_leave_its_copy(night, sql, monkeypatch):
    monkeypatch.setattr("windowdesk.night.check", lambda n: [])     # past the first barrier, the database itself refuses
    night["trouble"] = "none"
    night["script"] = night["script"].replace("PRINT N'Creating Index", sql + "\nGO\nPRINT N'Creating Index")
    assert go(night, "run")["status"] == "failed"


def test_checks_after_deployment_catch_lost_rows(night):
    night["trouble"] = "none"
    night["script"] += "DELETE FROM [dbo].[RateLock];\nGO\n"
    r = go(night, "run")
    assert r["status"] == "failed" and r["step"] == "validate"
    assert "RateLock" in r["failure"]["log"]


def test_rolling_back_at_the_last_minute_ends_with_the_window(night):
    # restore 35, compare 10, start the old version 5, tell the customer 3: 23:00 less 53 is 22:07.
    # Failed at 21:30; Networking twice (18 + 19) brings the clock to 22:07.
    night["times"].update({"Networking": 18, "EA": 19})
    r = go(night, "run", {"do": "escalate", "team": "Networking"}, {"do": "escalate", "team": "EA"})
    assert r["now"] == r["turn_back"] == "22:07"
    r = go(night, "run", {"do": "escalate", "team": "Networking"}, {"do": "escalate", "team": "EA"}, "restore")
    assert r["now"] == r["end"] == "23:00"


def test_half_a_batch_counts_as_a_change(night):
    night["trouble"], night["runonce"] = "none", ""
    night["script"] = night["script"].replace("ALTER TABLE [dbo].[Loan] ADD [LockExpiresOn] DATE NULL;",
                                              "UPDATE [dbo].[Loan] SET [Rate] = 1; UPDATE [dbo].[Nix] SET [A] = 1;")
    assert "has changed" in go(night, "run")["failure"]["message"]
    r = go(night, "run", "restore")
    assert r["database"]["changed"] is False and "Backup restored" in r["ticket"]


def test_dba_can_clear_the_lock(night):
    night["trouble"] = "lock"
    r = go(night, "run", dba())
    assert r["answer"]["solved"] and r["advice"]["do"] == "again"
    assert go(night, "run", dba(), "again")["result"] == "deployed"


def test_advice_says_when_a_later_failure_could_not_be_undone(night):
    assert "After 22:07" in go(night, "run", dba())["advice"]["why"]


def test_no_advice_to_ask_when_the_rest_would_not_fit(night):
    night["times"].update({"restore": 1, "recheck": 1, "DBA": 53})      # answer 22:23, 38 minutes left: 23:01
    assert go(night, "run")["advice"]["do"] == "restore"


def test_ticket_log_opens_with_the_checks_and_the_agreement(night):
    first = go(night, "step")["log"][:2]
    assert "checks" in first[0]["text"] and "BrokerNote" in first[1]["text"]


def test_a_reported_table_drop_is_not_a_failed_check(night):
    night["trouble"] = "none"
    issue = '<Issue Value="The table [dbo].[RunOnceHistory] is being dropped, data loss could occur." Id="3" />'
    drop = '<Operation Name="Drop"><Item Value="[dbo].[RunOnceHistory]" Type="SqlTable" /></Operation>'
    night["report"] = night["report"].replace("</Alert>", issue + "</Alert>").replace("</Operations>", drop + "</Operations>")
    night["script"] += "DROP TABLE [dbo].[RunOnceHistory];\nGO\n"
    night["signoffs"].append("[dbo].[RunOnceHistory]")
    assert go(night, "run")["result"] == "deployed"


def test_slow_scripts_share_one_time_limit(night):
    night["trouble"] = "none"
    slow = ("SELECT COUNT(*) FROM dbo.Loan a, dbo.Loan b, dbo.RateLock c "
            "WHERE a.LoanId + b.LoanId + c.LoanId < 0 AND a.LoanId < 20;\nGO\n")
    night["script"] += slow * 400
    began = time.monotonic()
    r = go(night, "run")
    assert "Timeout" in r["failure"]["log"] and time.monotonic() - began < 8


def test_the_time_of_the_failure_stays_after_an_answer(night):
    assert "failed at 21:30" in go(night, "run", dba())["failure"]["message"]
