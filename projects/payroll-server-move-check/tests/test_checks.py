"""Change a record and the result must change."""

from paymove import data
from paymove.sqlrun import connect


def on(path_name, *statements):
    def change(old, new):
        db = connect({"old": old, "new": new}[path_name])
        for sql in statements:
            db.execute(sql)
        db.close()

    return change


def test_start_state_of_records_jobs_and_servers(env):
    checks = env.run("C")["checks"]
    records = checks["records"]
    assert (records["tables"], records["matching"], records["added"]) == (data.TOTAL_TABLES, data.TOTAL_TABLES, 214)
    assert records["rows"] == data.TOTAL_ROWS
    assert checks["jobs"]["waiting"] == 17 and checks["jobs"]["status"] == "good"
    assert checks["servers"]["status"] == "good"


def test_a_missing_row_is_found(env):
    result = env.run("C", change=on("new", "DELETE FROM PS_JOB WHERE SEQNO < 3"))
    assert result["verdict"] == "NO_GO" and result["checks"]["records"]["status"] == "bad"
    assert "PS_JOB" in result["reason"]


def test_a_name_cut_by_one_letter_is_found_although_the_count_agrees(env):
    cut = "UPDATE PS_NAMES SET LAST_NAME = substr(LAST_NAME, 1, length(LAST_NAME) - 1) WHERE EMPLID = 'BW00000'"
    records = env.run("C", change=on("new", cut))["checks"]["records"]
    bad = [t for t in records["list"] if not t["same"]]
    assert [(t["table"], t["found"] == t["listed"]) for t in bad] == [("PS_NAMES", True)]


def test_a_job_set_to_run_on_both_sides_means_paid_twice(env):
    result = env.run("C", change=on("new", "UPDATE PSPRCSRQST SET RUNSTATUS = '5' WHERE PRCSNAME = 'BW_PAYCALC'"
                                            " AND RUNSTATUS = '4'"))
    assert result["verdict"] == "NO_GO" and "both" in result["reason"] and "BW_PAYCALC" in result["reason"]


def test_a_job_held_on_both_sides_is_paid_by_nobody(env):
    result = env.run("C", change=on("old", "UPDATE PSPRCSRQST SET RUNSTATUS = '4' WHERE PRCSNAME = 'BW_PAYFILE'"
                                            " AND RUNSTATUS = '5'"))
    assert result["verdict"] == "NO_GO" and "held on both" in result["reason"]


def test_a_job_tied_to_a_server_that_is_gone(env):
    sql = "UPDATE PSPRCSRQST SET SERVERNAMERQST = 'PSNT' WHERE PRCSNAME = 'BW_RETRO' AND RUNSTATUS <> '9'"
    result = env.run("C", change=lambda old, new: (on("old", sql)(old, new), on("new", sql)(old, new)))
    assert result["checks"]["jobs"]["status"] == "bad" and "PSNT" in result["reason"]


def test_two_of_a_role_in_one_fault_domain(env):
    sql = "UPDATE CUT_NEW_SERVER SET FAULT_DOMAIN = 'FAULT-DOMAIN-1' WHERE ROLE = 'web'"
    result = env.run("C", change=on("new", sql))
    assert result["checks"]["servers"]["status"] == "bad" and "web" in result["reason"]


def test_a_new_connection_fault_beats_the_open_point(env):
    sql = "UPDATE PSGATEWAY SET CONNURL = (SELECT CONNURL FROM PSGATEWAY WHERE CONNGATEWAYID = 'OUTSIDE')" \
          " WHERE CONNGATEWAYID = 'LOCAL'"
    result = env.run("A", change=on("new", sql))
    assert result["verdict"] == "NO_GO"
    assert result["checks"]["connections"]["bad_systems"] == 6


def test_the_same_message_delivered_twice(env):
    sql = "INSERT INTO PSIBRTNGDEFN VALUES ('HR_TO_BANK_2', 'PSFT_HR', 'BW_BANK', 'A')"
    result = env.run("C", change=on("new", sql))
    assert result["verdict"] == "NO_GO" and "twice" in result["reason"] and result["ping_said_success"]


def test_a_partner_that_refuses_the_new_address(env):
    result = env.run("C", settings={"refuses_new": ["BW_TAXFILE"]})
    assert result["verdict"] == "NO_GO" and "refused" in result["reason"] and "tax filing system" in result["reason"]
    assert result["ping_said_success"] is False
