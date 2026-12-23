import pytest

from releasegate.engine import Board, Refused


def test_pool_fault_passes_test_and_rolls_back_at_peak():
    board = Board()
    assert board.services["checkout-payments"]["results"]["test"]["ok"]
    result = board.promote("checkout-payments", "prod", "Sam", "peak")
    assert not result["ok"] and result["failed"]["monitor"] == "Failed requests"
    assert board.services["checkout-payments"]["versions"]["prod"] == "4.7.2"
    assert board.incidents[0]["restored"] == "4.7.2"


def test_same_fault_hides_on_a_quiet_morning():
    assert Board().promote("checkout-payments", "prod", "Sam", "quiet")["ok"]


def test_fixed_build_must_pass_test_again_then_ships():
    board = Board()
    board.promote("checkout-payments", "prod", "Sam")
    board.fix("checkout-payments")
    with pytest.raises(Refused, match="has not passed test"):
        board.promote("checkout-payments", "prod", "Sam")
    assert board.promote("checkout-payments", "test")["ok"]
    assert board.promote("checkout-payments", "prod", "Sam")["ok"]
    assert board.services["checkout-payments"]["versions"]["prod"] == "4.8.1"


def test_no_data_fails_the_stage_until_the_agent_is_back():
    board = Board()
    result = board.promote("advisor-availability", "test")
    assert result["failed"]["state"] == "No Data"
    assert board.services["advisor-availability"]["versions"]["test"] == "2.2.0"
    board.fix("advisor-availability")
    assert board.promote("advisor-availability", "test")["ok"]


def test_stale_restore_test_blocks_production():
    board = Board()
    with pytest.raises(Refused, match="47 days"):
        board.promote("call-routing", "prod", "Sam")
    board.fix("call-routing")
    assert board.promote("call-routing", "prod", "Sam")["ok"]


def test_production_needs_an_approver_and_runs_once():
    board = Board()
    with pytest.raises(Refused, match="approver"):
        board.promote("account-web", "prod", "  ")
    board.promote("account-web", "prod", "Sam")
    with pytest.raises(Refused, match="already"):
        board.promote("account-web", "prod", "Sam")


@pytest.mark.parametrize("env,name", [("dev", "account-web"), ("prod", "nope")])
def test_refuses_unknown_requests(env, name):
    with pytest.raises(Refused):
        Board().promote(name, env, "Sam")
