import time

import pytest
from fastapi.testclient import TestClient

from gatereplay.main import app

client = TestClient(app)


@pytest.fixture
def work():
    return client.get("/api/sample").json()


def replayed(work, **rule):
    r = client.post("/api/replay", json=work | {"rule": work["rule"] | rule})
    assert r.status_code == 200, r.text
    return r.json()


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_the_guided_path(work):
    strict = replayed(work)
    t = strict["totals"]
    assert (t["stopped"], t["escapes"], t["sev1_stopped"], t["sev1"], t["good_held"], t["good"]) == (4, 11, 1, 3, 15, 52)
    noisy = replayed(work, reruns="excuse")
    assert noisy["totals"]["good_held"] == 11 and noisy["totals"]["stopped"] == 3
    lost = next(e for e in noisy["escapes"] if e["id"] == "ESC-117")
    assert not lost["stopped"] and "excused as noise" in lost["why"]
    assert {w["release"]: w["held"] for w in noisy["waiting"]} == {"ERX-10": True, "SCH-10": False, "LAB-10": False}
    proof = replayed(work, reruns="excuse", unproven=True)
    assert proof["totals"]["sev1_stopped"] == 3 and proof["totals"]["good_held"] == 20
    assert all(w["held"] for w in proof["waiting"])


def test_the_plan_and_its_replay(work):
    out = replayed(work, reruns="excuse")
    plan = out["plan"]
    assert [c["id"] for c in plan["chosen"]] == ["working_env:Critical alert end to end", "new_test:Proxy access for family",
                                                 "working_env:Lab interface replay"]
    assert plan["value"] == 444 and plan["teams_on"] == ["E-prescribing", "Lab results", "Patient portal"]
    off = [t for t in plan["all_teams"] if t not in plan["teams_on"]]
    after = replayed(work, reruns="excuse", done=[c["id"] for c in plan["chosen"]], teams_off=off)
    assert after["totals"]["net"] == plan["value"] and after["totals"]["sev1_stopped"] == 3


def test_the_note_says_what_the_page_says(work):
    out = replayed(work, reruns="excuse")
    note = out["note"]
    assert "stopped 3 of 11 escaped defects (1 of 3 Sev 1) and held 11 of 52 good releases" in note
    assert "ERX-10 (E-prescribing): HOLD" in note and "SCH-10 (Scheduling): GO" in note
    assert "write the first test for Proxy access for family (4 days" in note
    off = replayed(work, teams_off=["E-prescribing"])["note"]
    assert "ERX-10 (E-prescribing): GO. The gate is off for this team. If it were on:" in off


def test_the_best_setting_can_be_used_and_is_checked(work):
    best = client.post("/api/best", json={"tables": work["tables"], "rule": work["rule"]}).json()
    assert replayed(work, **best["rule"])["totals"]["net"] == best["best"]["net"] == 420
    assert (best["check"]["stopped"], best["check"]["escapes"]) == (1, 4)


@pytest.mark.parametrize("table,old,new,said", [
    ("releases", "2026-12-22", "22.12.2026", "is not a day like"),
    ("releases", "waiting", "maybe", "must be shipped or waiting"),
    ("releases", "release,team", "rel,team", "missing: release"),
    ("results", "passed on rerun", "amber", "must be passed, failed"),
    ("results", "ERX-10,", "ERX-99,", "is not in the releases table"),
    ("escapes", ",1,52,", ",5,52,", "severity must be"),
    ("escapes", ",1,52,", ",1,nan,", "hours 'nan'"),
    ("escapes", "ERX-06", "ERX-10", "still waiting"),
])
def test_bad_rows_are_named(work, table, old, new, said):
    work["tables"][table] = work["tables"][table].replace(old, new, 1)
    r = client.post("/api/replay", json=work)
    assert r.status_code == 422 and said in r.json()["errors"][0] and r.json()["errors"][0].startswith(table)


def test_doubles_and_empty(work):
    double = work["tables"] | {"results": work["tables"]["results"] + work["tables"]["results"].splitlines()[1] + "\n"}
    r = client.post("/api/replay", json=work | {"tables": double})
    assert r.status_code == 422 and "two results" in r.json()["errors"][0]
    r = client.post("/api/replay", json=work | {"tables": {"releases": "", "results": "", "escapes": ""}})
    assert r.status_code == 422 and "first line must name the columns" in r.json()["errors"][0]


def test_tabs_semicolons_and_extra_columns(work):
    t = work["tables"]
    tabs = {"releases": "\ufeff" + t["releases"].replace(",", ";"), "results": t["results"].replace(",", "\t"),
            "escapes": "\n".join(x + (",owner" if i == 0 else ",x") for i, x in enumerate(t["escapes"].splitlines()))}
    assert replayed(work | {"tables": tabs})["totals"] == replayed(work)["totals"]


def test_no_escapes_and_no_results_still_answer(work):
    t = work["tables"] | {"escapes": "escape,release,flow,severity,hours,found,what\n",
                          "results": "release,test,flow,layer,result\n"}
    out = replayed(work | {"tables": t})
    assert out["totals"]["holds"] == 0 and out["plan"]["chosen"] == []
    assert client.post("/api/best", json={"tables": t, "rule": work["rule"]}).json()["best"]["net"] == 0


def test_numbers_out_of_range_use_the_words_of_the_page(work):
    r = client.post("/api/replay", json=work | {"rule": work["rule"] | {"hold_hours": -1}})
    assert r.status_code == 422 and r.json()["errors"][0].startswith("Hours one hold costs")


def test_a_huge_body_is_refused(work):
    work["tables"]["results"] += "x" * 2_000_001
    assert client.post("/api/replay", json=work).status_code == 413


def test_full_size_exports_answer_in_time():
    teams, rel, res, esc = 10, ["release,team,date,flows,state"], ["release,test,flow,layer,result"], []
    for i in range(400):
        t = i % teams
        rel.append(f"R{i},T{t},2026-{1 + i // 34:02d}-{1 + i % 28:02d},F{t}a|F{t}b,shipped")
        for k in range(20):
            state = "passed on rerun" if (i // teams + k) % 3 == 0 else "blocked" if (i + k) % 17 == 0 else "passed"
            res.append(f"R{i},T{t} test {k},F{t}{'abcd'[k % 4]},ui,{state}")
        if i % 2 == 0:
            esc.append(f"E{i},R{i},F{t}{'ab'[i % 4 // 2]},{1 + i % 4},20,2027-01-01,x")
    tables = {"releases": "\n".join(rel), "results": "\n".join(res),
              "escapes": "\n".join(["escape,release,flow,severity,hours,found,what", *esc])}
    sample = client.get("/api/sample").json()
    work = sample | {"tables": tables, "rule": sample["rule"] | {"reruns": "excuse"}}
    start = time.perf_counter()
    assert client.post("/api/replay", json=work).status_code == 200
    middle = time.perf_counter()
    assert client.post("/api/best", json={"tables": tables, "rule": work["rule"]}).status_code == 200
    print(middle - start, time.perf_counter() - middle)
    assert middle - start < 10 and time.perf_counter() - middle < 20


def test_a_name_too_long_to_switch_is_refused_with_its_line(work):
    work["tables"]["releases"] = work["tables"]["releases"].replace("Care gaps", "x" * 201)
    r = client.post("/api/replay", json=work)
    assert r.status_code == 422 and "team is longer than 200 characters" in r.json()["errors"][0]


def test_repairs_can_be_added_many_times(work):
    assert replayed(work, done=[f"steady_test:{i}" for i in range(80)])["totals"]["stopped"] == 4


def test_the_note_counts_one_defect_as_one(work):
    note = replayed(work)["note"]
    assert "Clinician charting: this rule stops none of its escaped defects (1)" in note


def test_a_go_without_proof_says_so(work):
    strict = replayed(work)
    lab = next(w for w in strict["waiting"] if w["release"] == "LAB-10")
    assert not lab["held"] and lab["unproven"] == [
        "No test on Critical result alert gave an answer: Critical alert end to end was blocked."]
    assert "LAB-10 (Lab results): GO. Nothing in the rule stops it. Not proven: No test on Critical" in strict["note"]
    # An excused rerun proves nothing either. A held release already has its reason.
    noisy = {w["release"]: w["unproven"] for w in replayed(work, reruns="excuse")["waiting"]}
    assert "often needs a rerun" in noisy["SCH-10"][0] and noisy["ERX-10"] == []
    off = replayed(work, unproven=True, teams_off=["Lab results"])["waiting"]
    assert next(w for w in off if w["release"] == "LAB-10")["unproven"] == []  # the switched-off reason says it
