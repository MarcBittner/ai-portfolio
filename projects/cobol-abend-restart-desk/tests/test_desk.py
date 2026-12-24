import pytest
from fastapi.testclient import TestClient

from restartdesk import desk, night
from restartdesk.main import app

client = TestClient(app, raise_server_exceptions=False)
SAMPLE = night.read(night.SAMPLE)


def try_restart(program, start, accounts, payments=SAMPLE, every=5):
    return desk.restart(payments, every, program, start, accounts)


def test_the_job_stops_on_the_blank_amount_with_two_updates_after_the_checkpoint():
    now = desk.tonight(SAMPLE, 5)
    assert (now["stopped"], now["record"], now["account"], now["checkpoint"], now["after_checkpoint"]) == (True, 13, "100142", 10, [11, 12])
    assert "'PAY-AMOUNT'" in now["run"]["abend"]
    assert "SUBTRACT PAY-AMOUNT" in next(line["text"] for line in now["source"] if line["here"])
    amount = next(c for c in now["cells"] if c["name"] == "PAY-AMOUNT")
    assert (amount["offset"], amount["length"], amount["hex"]) == (15, 5, "2020202020")


def test_the_released_program_stops_again_whatever_the_restart():
    for start in ("top", "checkpoint"):
        for accounts in ("as_left", "backed_out", "restored"):
            plan = try_restart("released", start, accounts)
            assert plan["stopped"] and not plan["safe"]


# Payments 1 to 12 are 210 + 385.50 + 255 + 140.25 + 333 + 98.40 + 120 - 52 + 195.85 + 131 = 1817.00, then 458 + 42 = 500.00
@pytest.mark.parametrize("start, accounts, twice, twice_total, never, never_total", [
    ("top", "as_left", 12, "2,317.00", 0, "0.00"),
    ("top", "backed_out", 10, "1,817.00", 0, "0.00"),
    ("top", "restored", 0, "0.00", 0, "0.00"),
    ("checkpoint", "as_left", 2, "500.00", 0, "0.00"),
    ("checkpoint", "backed_out", 0, "0.00", 0, "0.00"),
    ("checkpoint", "restored", 0, "0.00", 10, "1,817.00"),
])
def test_each_restart_of_the_changed_program_against_totals_worked_out_by_hand(start, accounts, twice, twice_total, never, never_total):
    plan = try_restart("changed", start, accounts)
    assert (plan["twice"], plan["twice_total"], plan["never"], plan["never_total"]) == (twice, twice_total, never, never_total)
    assert plan["safe"] == (twice == never == 0)
    # The job itself cannot tell: it reports the same result for right and wrong accounts.
    assert plan["code"] == 4 and plan["says"].startswith("Suspense by difference")
    assert plan["suspense"] == [{"account": "100142", "reference": "BRANCH 04"}] and plan["missing_amount"] == "80.00"
    assert plan["rejects"] == ["100999"]


def test_the_proof_names_the_account_and_the_payments():
    wrong = try_restart("changed", "checkpoint", "as_left")["wrong"]
    assert wrong == [{"account": "100148", "name": "LINDEN, EVA", "opening": "27,500.00", "should": "27,000.00", "is": "26,500.00", "off": "-500.00",
                      "twice": [11, 12], "never": []}]


def test_back_out_uses_the_oldest_image_when_an_account_was_paid_twice_after_the_checkpoint():
    # Records 11 and 12 both pay account 100148. Newest first, or the balance would end one payment too low.
    assert try_restart("changed", "checkpoint", "backed_out")["safe"]


def test_a_checkpoint_after_each_record_leaves_nothing_to_back_out():
    assert desk.tonight(SAMPLE, 1)["after_checkpoint"] == []
    assert try_restart("changed", "checkpoint", "as_left", every=1)["safe"]


def test_a_stop_before_the_first_checkpoint():
    early = night.read("100101, 10.00\n100102, X'0000000000'\n100101, 5.00")
    now = desk.tonight(early, 5)
    assert (now["record"], now["checkpoint"], now["after_checkpoint"]) == (2, 0, [1])
    assert not try_restart("changed", "checkpoint", "as_left", early)["safe"]
    assert try_restart("changed", "checkpoint", "backed_out", early)["safe"]


def test_two_bad_records_go_to_suspense_together():
    two = night.read("100101, 10.00\n100102, X'2020202020'\n100107, X'3030303530'\n100110, 1.00\nTRAILER, 4, 31.00")
    plan = try_restart("changed", "checkpoint", "backed_out", two)
    assert plan["safe"] and len(plan["suspense"]) == 2 and plan["missing_amount"] == "20.00"


def test_a_trailer_that_does_not_fit_is_out_of_balance():
    wrong = night.read("100101, 10.00\n100102, X'2020202020'\nTRAILER, 5, 31.00")
    plan = try_restart("changed", "checkpoint", "backed_out", wrong)
    assert plan["code"] == 8 and not plan["safe"]


def test_both_releases_write_the_same_files_for_good_payments():
    result = desk.compare(SAMPLE, 5)
    assert result["same"] and result["payments"] == 30 and result["edge_cases"] == 7
    assert result["report_added"] == ["PAYPOST  SUSPENSE  000000"]


def test_the_comparison_can_fail(monkeypatch):
    post = desk.job.Folder.post
    monkeypatch.setattr(desk.job.Folder, "post", lambda self, release, restart, every: post(self, release, restart, every if release == "released" else every + 1))
    assert not desk.compare(SAMPLE, 5)["same"]


def test_a_change_record_exists_only_for_a_safe_restart():
    text = desk.change_record(SAMPLE, 5, "changed", "checkpoint", "backed_out")
    for part in ("record 13 of 24", "X'2020202020'", "takes back the 2 updates after record 10", "80.00", "All 12 account balances"):
        assert part in text
    with pytest.raises(desk.Refused):
        desk.change_record(SAMPLE, 5, "changed", "top", "as_left")


def test_api_answers_wrong_input_in_plain_words():
    def post(path, body):
        r = client.post(path, json=body)
        return r.status_code, r.json().get("message", "")

    assert post("/api/tonight", {"payments": "100101; 5"}) == (422, "Line 1: write account, amount, reference.")
    assert post("/api/tonight", {"payments": ""})[0] == 422
    assert post("/api/tonight", {"payments": "100101, 1e5"})[0] == 422
    assert post("/api/tonight", {"payments": "100101, 99999999.00"})[0] == 422
    assert post("/api/tonight", {"payments": "\n".join(["100101, 1.00"] * 201)})[0] == 422
    assert post("/api/tonight", {"every": 0}) == (422, "The checkpoint interval must be a whole number from 1 to 200.")
    clean = {"payments": "100101, 5.00", "program": "changed", "start": "top", "accounts": "restored"}
    assert post("/api/restart", clean) == (409, "The job did not stop on this file, so there is nothing to restart.")
    assert client.post("/api/tonight", content=b"x" * 90_000).status_code == 413
    assert client.post("/api/tonight", content=b"{").status_code == 422
    assert client.get("/health").json() == {"status": "ok"}


def test_a_pasted_dump_shows_which_records_are_bad():
    good, bad = SAMPLE.payments[0].record().hex(), SAMPLE.payments[12].record().hex()
    book = client.get("/api/sample").json()["copybook"]
    answer = client.post("/api/decode", json={"copybook": book, "hex": good + bad + good, "record": 2}).json()
    assert (answer["length"], answer["records"], answer["faulty"]) == (40, 3, [2])
    assert answer["layouts"] == ["PAY-RECORD", "PAY-TRAILER-RECORD"]
    assert client.post("/api/decode", json={"copybook": book, "hex": "zz"}).status_code == 422


def test_two_readers_at_once_do_not_share_files():
    from concurrent.futures import ThreadPoolExecutor
    other = night.read("100101, 10.00\n100102, X'2020202020'")
    with ThreadPoolExecutor(8) as pool:
        jobs = [pool.submit(try_restart, "changed", "checkpoint", "as_left", n) for n in [SAMPLE, other] * 8]
        assert [j.result()["twice"] for j in jobs] == [2, 1] * 8
