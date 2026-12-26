import threading

import pytest
from fastapi.testclient import TestClient

from auditodds.main import app, sample
from auditodds.make_sample import write
from auditodds.records import FILES

client = TestClient(app)


def desk(**body):
    return client.post("/api/desk", json=body)


def test_sample_is_what_the_generator_writes(tmp_path):
    write(tmp_path)
    for k in FILES:
        assert (tmp_path / f"{k}.csv").read_text() == sample()[k]


def test_health_and_sample_headers():
    assert client.get("/health").json() == {"ok": True}
    assert client.get("/api/sample").headers["cache-control"] == "private, no-store"


def test_planned_window_and_best_plan():
    r = desk(fixes=[]).json()
    assert r["chosen"] == r["planned"]
    best = desk().json()
    assert best["chosen"] == best["best"]
    assert best["chosen"]["at_risk"] < r["chosen"]["at_risk"]
    assert "Regional bank" in best["board"][-1]


def test_a_letter_changes_the_window():
    r = desk(letters=["Regional bank"]).json()
    assert r["best"]["start"] == "2026-04-01"
    assert "signed letter" in " ".join(r["board"])


def test_only_windows_that_can_be_chosen_are_offered():
    r = desk(chosen_start="2026-02-01", chosen_end="2026-12-31", fixes=[]).json()
    assert r["starts"][-1] == "2026-10-01"
    for start in r["starts"]:
        assert desk(chosen_start=start, chosen_end="2026-12-31", fixes=[]).status_code == 200
    r = desk(chosen_start="2026-11-01", chosen_end="2027-01-31", fixes=[]).json()
    assert r["ends"][0] == "2027-01-31"


def test_two_visitors_do_not_see_each_other():
    files = {**sample(), "contracts": "customer,yearly_usd,needs_by,no_gap,clean_opinion\nOnly one,100,,no,yes\n"}
    got = {}

    def visit(name, body):
        got[name] = [desk(**body).json() for _ in range(4)]

    threads = [threading.Thread(target=visit, args=a) for a in (("own", {"files": files}), ("sample", {}))]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert {len(r["chosen"]["contracts"]) for r in got["own"]} == {1}
    assert {len(r["chosen"]["contracts"]) for r in got["sample"]} == {5}


@pytest.mark.parametrize("control", ["CHG-1", "CHG-2", "ACC-1", "VUL-1", "VEN-1"])
def test_evidence_dated_today_cures_no_past_failure(control):
    r = desk(fixes=[]).json()
    c = next(c for c in r["controls"] if c["id"] == control)
    assert c["records"]
    for rec in c["records"]:
        late = client.post("/api/late-evidence", json={"control": control, "id": rec["id"]}).json()
        assert late["ok"] is False and late["reason"]


@pytest.mark.parametrize(
    "body,why",
    [
        ({"start": "2026-12-01"}, "at least 3 months"),
        ({"chosen_start": "2026-12-01", "fixes": []}, "at least 3 months"),
        ({"end": "2029-01-31"}, "at most a year from today"),
        ({"start": "1990-01-01", "last_report_end": "1989-01-01"}, "at most 3 years"),
        ({"last_report_end": "2026-02-01"}, "must end before"),
        ({"budget": -1}, "Budget"),
        ({"days": {"CHG-1": 1e9}}, "Engineering days"),
        ({"fixes": ["NOPE"]}, "Unknown control"),
        ({"today": "soon"}, "Today"),
    ],
)
def test_nonsense_gets_a_sentence(body, why):
    r = desk(**body)
    assert r.status_code == 422
    assert why in r.json()["error"]


def test_a_bad_file_names_the_line():
    files = {**sample(), "leavers": "id,person,left_at,removed_at\nL1,A,2026-13-01,\n"}
    r = desk(files=files)
    assert (r.status_code, r.json()["error"][:16]) == (422, "Leavers, line 2:")


def test_empty_tables_are_not_a_crash():
    r = desk(files={k: ",".join(v) + "\n" for k, v in FILES.items()}).json()
    assert r["chosen"]["qualified"] == 0 and r["chosen"]["at_risk"] == 0


def test_the_numbers_in_the_readme():
    r = desk(fixes=[]).json()
    letter = desk(letters=["Regional bank"]).json()["best"]
    shown = [(f"{p['qualified']:.0%}", round(p["at_risk"] / 1000)) for p in (r["planned"], r["best"], letter)]
    assert shown == [("69%", 1816), ("62%", 1635), ("30%", 802)]
    assert (r["best"]["days"], r["ask"]["gap"]) == (8, 59)


def test_failures_left_out_of_the_window_are_counted_for_the_letter():
    planned = desk(fixes=[]).json()
    assert planned["chosen"]["left_out"] == 0
    assert "tell the auditor about each of them" in " ".join(planned["board"])
    moved = desk(letters=["Regional bank"]).json()
    # The 43 changes from March and one contractor lie between the last report and 1 April.
    assert moved["chosen"]["left_out"] == planned["ask"]["left_out"] == 44
    assert "names the 44 failures" in " ".join(moved["board"])


def test_too_many_contracts_are_refused_instead_of_filling_the_memory():
    head = "customer,yearly_usd,needs_by,no_gap,clean_opinion\n"
    files = {**sample(), "contracts": head + "".join(f"C{i},1,,yes,yes\n" for i in range(201))}
    r = desk(files=files)
    assert (r.status_code, r.json()["error"]) == (422, "Contracts: more than 200 rows")


def test_a_request_that_is_too_large_is_refused_before_it_is_read():
    r = client.post("/api/desk", content=b"x" * 9_000_000)
    assert r.status_code == 413 and "8 MB" in r.json()["error"]
    r = client.post("/api/desk", content=iter([b"x" * 1000]))
    assert r.status_code == 411 and r.json()["error"]


@pytest.mark.parametrize("severity,found", [("medium", "2026-03-01"), ("high", "2026-11-10")])
def test_late_evidence_for_a_finding_that_is_not_tested_gets_a_sentence(severity, found):
    files = {**sample(), "findings": f"id,title,severity,found_at,fixed_at,accepted_at\nF1,a,{severity},{found},,\n"}
    r = client.post("/api/late-evidence", json={"control": "VUL-1", "id": "F1", "files": files})
    assert (r.status_code, r.json()["error"]) == (422, "This record has not failed")
