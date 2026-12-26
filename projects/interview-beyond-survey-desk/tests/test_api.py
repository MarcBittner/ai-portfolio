import csv
import io

import pytest
from fastapi.testclient import TestClient

from beyondsurvey import main, reproduce

web = TestClient(main.app)


def ledger(**kw):
    r = web.post("/api/ledger", json=kw)
    assert r.status_code == 200, r.text
    return r.json()


def verdicts(out):
    return {r["id"]: r["verdict"] for r in out["reasons"]}


def example():
    e = web.get("/api/example").json()

    def text(rows):
        f = io.StringIO()
        w = csv.DictWriter(f, rows[0])
        w.writeheader()
        w.writerows(rows)
        return f.getvalue()
    return {k: text(e[k]) for k in ("respondents", "survey", "turns")}


def test_the_sample_loses_a_finding_at_each_step():
    out = ledger()
    assert (out["interviews"], out["people"], out["asked"]) == (3000, 1000, 9)
    assert out["left"] == {"all": 7, "own": 5, "first": 4, "panels": 2}
    assert verdicts(out) == {
        "listened": "write", "mistake": "write", "cost": "have", "conflict": "have", "rushed": "echo",
        "privacy": "echo", "money": "carry", "treated": "panel", "politics": "open", "family": "gap"}


def test_a_different_floor_changes_the_advice_and_marks_it_exploratory():
    out = ledger(floor=0.15)
    assert out["changed"] and verdicts(out)["listened"] != "write"
    assert all("Exploratory" in r["sentence"] for r in out["reasons"])
    assert not any("Exploratory" in r["sentence"] for r in ledger()["reasons"])


def test_a_phrase_added_to_the_codebook_is_counted():
    book = ledger()["codebook"]
    more = ledger(codebook=book.replace("listened | Not being listened to | asked | ",
                                        "listened | Not being listened to | asked | feeling like a number; "))
    pick = [next(r for r in o["reasons"] if r["id"] == "listened") for o in (ledger(), more)]
    assert pick[1]["steps"]["first"]["p"] > pick[0]["steps"]["first"]["p"]


def test_a_correction_moves_one_interview_and_can_be_undone():
    ask = {"reason": "listened", "bin": "counted"}
    before = web.post("/api/evidence", json=ask).json()
    change = [{"interview": before["interview"]["key"], "reason": "listened", "action": "remove"}]
    after = web.post("/api/evidence", json=ask | {"changes": change}).json()
    assert after["total"] == before["total"] - 1
    assert web.post("/api/evidence", json=ask).json()["total"] == before["total"]


@pytest.mark.parametrize("name", ["counted", "after_survey", "prompted", "ticked"])
def test_the_evidence_adds_up_to_the_count_in_the_ledger(name):
    r = next(r for r in ledger()["reasons"] if r["id"] == "money")
    e = web.post("/api/evidence", json={"reason": "money", "bin": name}).json()
    assert e["total"] == r["counts"][name] > 0


def test_prompted_evidence_shows_where_the_interviewer_named_it():
    i = web.post("/api/evidence", json={"reason": "privacy", "bin": "prompted"}).json()["interview"]
    hit = next(f for t in i["turns"] for f in t["found"] if f["reason"] == "privacy")
    assert hit["origin"] == "prompted"


def test_schooling_gap_runs_through_the_follow_ups():
    groups = web.post("/api/for-whom", json={"column": "education"}).json()["groups"]
    school = next(g for g in groups if g["name"] == "High school or less")
    assert school["reading"] == "follow"
    assert abs(school["same"]["d"]) < abs(school["gap"]["d"]) / 2


def test_own_files_go_through_the_same_rule():
    out = ledger(files=example())
    assert (out["people"], out["interviews"], out["left_out"]) == (60, 180, 0)


def test_the_saved_table_gives_the_same_figures(tmp_path, capsys):
    rows = web.post("/api/coded", json={}).json()
    f = tmp_path / "coded.csv"
    with f.open("w", newline="") as h:
        w = csv.DictWriter(h, rows[0])
        w.writeheader()
        w.writerows(rows)
    reproduce.main([str(f)])
    lines = [x.split(",") for x in capsys.readouterr().out.strip().splitlines()[1:]]
    for line, r in zip(lines, ledger()["reasons"], strict=True):
        assert (line[0], line[-1]) == (r["id"], r["verdict"])
        assert line[3] == f"{100 * r['steps']['first']['p']:.1f}"


@pytest.mark.parametrize("body, says", [
    ({"floor": 0}, "floor"), ({"floor": "x"}, "floor"), ({"codebook": ""}, "no reason"), ({"topic": "Mars"}, "topic"),
    ({"codebook": "x" * 60_001}, "The codebook is too long"),
    ({"files": {"respondents": "", "survey": "", "turns": ""}}, "Respondents"), ({"color": 1}, "color")])
def test_wrong_input_gets_a_sentence(body, says):
    r = web.post("/api/ledger", json=body)
    assert r.status_code == 422
    assert says in r.json()["error"]


def test_too_large_and_not_json():
    assert web.post("/api/ledger", content=b"x" * (main.MAX_BODY + 1)).status_code == 413
    assert web.post("/api/ledger", content=b"{").status_code == 422


def test_answers_are_not_kept_by_a_cache():
    for r in (web.post("/api/ledger", json={}), web.post("/api/coded", json={}), web.get("/api/example")):
        assert r.headers["cache-control"] == "private, no-store"


def test_second_reading_without_a_model_says_so(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    key = web.post("/api/evidence", json={"reason": "listened", "bin": "unread"}).json()["interview"]["key"]
    r = web.post("/api/second-reading", json={"interview": key}).json()
    assert r["by"] == "rules" and r["unread"]


def test_health():
    assert web.get("/health").json() == {"ok": True}
