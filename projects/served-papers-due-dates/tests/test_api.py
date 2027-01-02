import os
from pathlib import Path


def approve(client, base, *lines):
    return client.post(f"{base}/approvals", json={"approvals": [
        {"line_id": x["id"], "fingerprint": x["fingerprint"]} for x in lines]})


def test_nothing_is_listed_before_the_button(client):
    mid = client.get("/api/session").json()["matter_id"]
    first = client.get(f"/api/matters/{mid}").json()
    assert (first["found"], first["lines"], len(first["papers"])) == (False, [], 3)


def test_the_ai_date_is_stopped_and_said_to_be_planted(case):
    stopped = [x["stopped"] for x in case[1]["lines"] if x["stopped"]]
    assert stopped == [{"ai": "2027-02-19", "rule": "2027-02-16", "planted": True}]


def test_a_later_paper_takes_the_approval_only_from_the_lines_that_moved(client, case):
    base, matter = case
    assert approve(client, base, *matter["lines"]).status_code == 200
    after = client.post(f"{base}/papers", json={"next": "trial_moved"}).json()
    assert after["change"] == "3 dates moved, 2 stand. 3 need your approval again."
    state = {x["event"]: (x["approved"], x["moved_from"], x["approval_lost"]) for x in after["lines"]}
    assert state["admissions_answer"] == ("2027-02-16", None, False)
    assert state["discovery_close"] == ("2027-04-30", None, False)
    assert state["trial"] == (None, "2027-06-14", True)
    assert state["expert_names"] == (None, "2027-03-16", True)


def test_an_old_tab_gets_409_with_the_new_day_and_nothing_is_approved(client, case):
    base, old = case
    client.post(f"{base}/papers", json={"next": "trial_moved"})
    answer = approve(client, base, *old["lines"])
    assert answer.status_code == 409
    assert answer.json()["line"]["day"] == "2027-05-11"
    assert "May 11" in answer.json()["detail"]
    assert not any(x["approved"] for x in client.get(base).json()["lines"])


def test_talk_moves_nothing_and_says_why(client, case):
    after = client.post(f"{case[0]}/papers", json={"next": "june_may_slip"}).json()
    assert after["change"] == "Nothing moved. Only the judge can move the trial. This email is no order."


def test_old_states_can_be_read_again_and_reset_brings_back_the_first_visit(client, case):
    base = case[0]
    after = client.post(f"{base}/papers", json={"next": "extension"}).json()
    assert after["lines"][0]["day"] == "2027-03-02"
    first = client.get(f"{base}/entries/{after['history'][0]['entry_id']}").json()
    assert first["lines"][0]["day"] == "2027-02-16"
    assert client.post(f"{base}/papers", json={"next": "extension"}).status_code == 409
    client.post("/api/reset")
    mid = client.get("/api/session").json()["matter_id"]
    assert client.get(f"/api/matters/{mid}").json()["found"] is False


def test_a_request_may_not_name_a_firm(client, case):
    assert client.post(f"{case[0]}/papers", json={"next": "extension", "firm": "B"}).status_code == 422
    assert client.post(f"{case[0]}/approvals", json={"approvals": []}).status_code == 422


def test_two_visitors_do_not_see_each_other(client, case):
    from fastapi.testclient import TestClient

    from duedates.api import app

    other = TestClient(app)
    other.get("/api/session")
    assert other.get(case[0]).status_code == 404


def test_only_two_hundred_visitors_are_kept(client):
    from duedates import store
    from duedates.api import visitors

    first = visitors.start()
    for _ in range(store.MAX_VISITORS):
        visitors.start()
    assert visitors.firm(first) is None
    assert len(os.listdir(visitors.root)) == store.MAX_VISITORS
    assert Path(visitors.root).is_dir()


def test_an_agreed_day_keeps_the_count_of_statements_in_the_title(client, case):
    after = client.post(f"{case[0]}/papers", json={"next": "extension"}).json()
    assert after["lines"][0]["what"] == "Answer the fourteen statements"


def test_the_change_sentence_stays_true_after_approving_again(client, case):
    base, matter = case
    approve(client, base, *matter["lines"])
    after = client.post(f"{base}/papers", json={"next": "trial_moved"}).json()
    again = approve(client, base, *[x for x in after["lines"] if not x["approved"]]).json()
    assert again["change"] == "3 dates moved, 2 stand."
