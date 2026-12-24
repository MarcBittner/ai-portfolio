import pytest
from build import ALWAYS, LAPSED, Company
from fastapi.testclient import TestClient

from stallfinder import main, note
from stallfinder.loader import DataError, load
from stallfinder.rules import diagnose

client = TestClient(main.app)


@pytest.fixture(autouse=True)
def no_model(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def review(**body):
    r = client.post("/api/review", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def named(d, name):
    return next(g for g in d["groups"] if g["name"] == name)


def test_sample_tells_the_story_the_screen_promises():
    d = review()
    h = d["headline"]
    assert (h["groups"], h["action"], h["training"]) == (10, 7, 1)
    assert (h["booked"], h["hold"], h["booked_hours"], h["hold_hours"], h["hold_days"]) == (4, 3, 52, 36, 6)
    assert {g["name"]: g["first_break"] for g in d["groups"] if g["steps"]} == {
        "Eastmere Engineering": "allowed", "Northgate Engineering": "allowed", "Northgate Shop floor": "access",
        "Northgate Purchasing": "skill", "Pier Nine Field service": "job", "Harlow Quality": "worth",
        "Harlow Planning": "backing"}


def test_sample_plan_leaves_out_the_largest_gap_and_prices_insisting_on_it():
    p = review()["plan"]
    assert [x["name"] for x in p["left_out"]] == ["Northgate Shop floor"]
    forced = review(must=["northgate|shop floor"])["plan"]
    assert "Northgate Shop floor" in [x["name"] for x in forced["chosen"]]
    assert forced["price_of_must"] == pytest.approx(p["gain_hours"] - forced["gain_hours"], abs=0.11) and \
        forced["price_of_must"] > 0


def test_a_fix_moves_one_visitor_and_not_the_next():
    fixed = review(assume={"eastmere|engineering": ["allowed"]})
    assert named(fixed, "Eastmere Engineering")["first_break"] == "backing"
    assert named(review(), "Eastmere Engineering")["first_break"] == "allowed"


def test_sample_survives_the_round_trip_through_the_reader_s_own_files():
    files = client.get("/api/sample").json()
    own = review(files=files)
    assert own["groups"] == review()["groups"] and own["sample"] is False
    row = "Eastmere,Engineering,controlled,"
    files["groups"] = files["groups"].replace(row + "no", row + "yes")
    assert named(review(files=files), "Eastmere Engineering")["first_break"] == "allowed"  # people are still stopped


def test_money_by_hand():
    c = Company().group().add(6, weeks=ALWAYS, runs=2).add(4, weeks=LAPSED)
    m = review(files=c.files(), settings={"licence": 30, "hour_value": 60})["money"]
    # 6 x 2 x 30 min = 6 h a week, 26 h a month, 1560. Ten licences cost 300, six steady users, 50 each.
    assert (m["timed_week"], m["value_month"], m["licence_month"], m["per_steady"]) == (6, 1560, 300, 50)
    assert m["idle"] == 0 and m["break_even_week"] == 1.2


@pytest.mark.parametrize("change,says", [
    (lambda f: f.update(people=""), "people: the file is empty"),
    (lambda f: f.update(people=f["people"].replace("person_id", "email", 1)), "remove the column email"),
    (lambda f: f.update(usage=f["usage"].replace("runs", "count", 1)), "usage: missing column runs"),
    (lambda f: f.update(usage=f["usage"].replace(",2,Quote", ",9,Quote", 1)), "usage row 2: days is '9'"),
    (lambda f: f.update(usage=f["usage"].replace("2026-10-26", "26/10/2026", 1)), "expected a date like"),
    (lambda f: f.update(groups=f["groups"].replace("open", "secret")), "expected open or controlled"),
    (lambda f: f.update(people=f["people"] + "\nP1,Mill,Buying,yes,,"), "listed twice"),
    (lambda f: f.update(people=f["people"] + "\nP99,Moon,Buying,yes,,"), "not in the groups file"),
    (lambda f: f.update(workflows=f["workflows"] + "\nX,nan,1,1,5"), "expected a number"),
])
def test_bad_files_are_refused_with_the_row(change, says):
    f = Company().group().add(8, weeks=ALWAYS).files()
    change(f)
    r = client.post("/api/review", json={"files": f})
    assert r.status_code == 422 and says in " ".join(r.json()["problems"])


def test_blank_lines_do_not_shift_the_row_in_the_message():
    f = Company().group().add(8, weeks=ALWAYS).files()
    f["usage"] = f["usage"].replace(",2,Quote", ",9,Quote", 1).replace("blocked\n", "blocked\n\n\n", 1)
    r = client.post("/api/review", json={"files": f})
    assert "usage row 4: days is '9'" in r.json()["problems"][0]


def test_a_group_missing_from_the_groups_file_is_reported_once():
    f = Company().group().add(8, weeks=ALWAYS).files()
    f["groups"] = f["groups"].replace("Mill", "Moon")
    r = client.post("/api/review", json={"files": f})
    assert r.json()["problems"] == ["people row 2: Mill Buying is not in the groups file (8 rows in all)"]


def test_spreadsheet_exports_with_semicolons_and_a_byte_mark_are_read():
    f = {k: "\ufeff" + v.replace(",", ";") for k, v in Company().group().add(8, weeks=ALWAYS).files().items()}
    assert len(load(f).people) == 8


def test_long_problem_lists_are_cut_but_counted():
    with pytest.raises(DataError) as e:
        load(Company().group().add(8, weeks=ALWAYS).files() | {
            "people": "person_id,site,function,licensed,trained_on,check_score\n" + "A,Mill,Buying,maybe,,\n" * 40})
    assert len(e.value.problems) == 13 and "more like these" in e.value.problems[-1]


def test_too_large_and_unknown_requests():
    assert client.post("/api/review", content=b"x" * (main.MAX_BODY + 1)).status_code == 413
    assert client.post("/api/idea", json={"group": "no|where", "action": "workshop"}).status_code == 404
    assert client.post("/api/idea", json={"group": "harlow|planning", "action": "dance"}).status_code == 422
    assert client.post("/api/note", json={"group": "head office|finance"}).status_code == 409


def sample_group(name):
    from stallfinder import sample
    return named(diagnose(load(sample.files()), {}, 50), name)


def test_every_fixed_note_passes_the_check_the_model_has_to_pass():
    from stallfinder import sample
    groups = diagnose(load(sample.files()), {}, 50)["groups"]
    for g in (g for g in groups if g["steps"]):
        f = note.facts(g)
        assert note.problem(note.template(f), f, g["steps"][0]["action"]) == ""


@pytest.mark.parametrize("draft,why", [
    ("In Harlow Planning 80 people wait. Tell them what you expect.", "figure"),
    ("In Harlow Planning, about half use it. Tell them what you expect.", "vague"),
    ("Tell the group what you expect of them.", "name the group"),
    ("Harlow Planning is behind. Could we talk?", "mention the request"),
    ("Harlow Planning needs a workshop. Tell them what you expect.", "proposed training"),
    ("Harlow Planning: say what you expect. This will save time.", "promised"),
    ("In Harlow Planning ninety people wait. Tell them what you expect.", "figure"),
    ("In Harlow Planning a quarter of them use it. Tell them what you expect.", "vague"),
])
def test_a_wrong_draft_is_thrown_away_and_the_rules_take_over(draft, why):
    out = note.write(sample_group("Harlow Planning"), chat=lambda *_: (draft, "a model"))
    assert out["by"] == "rules" and why in out["check"] and "Harlow Planning" in out["text"]


def test_a_good_draft_is_kept_and_named():
    draft = "In Harlow Planning, 8 of 22 people use it in most weeks. Please tell them which task you expect it for."
    out = note.write(sample_group("Harlow Planning"), chat=lambda *_: (draft, "a model"))
    assert out == {"text": draft, "by": "model", "source": "Written by a model", "check": out["check"]}


def test_note_when_the_gateway_is_down(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    r = client.post("/api/note", json={"group": "harlow|planning"})
    assert r.status_code == 200 and r.json()["by"] == "rules" and "did not answer" in r.json()["check"]


def test_the_headline_stops_asking_once_every_fix_is_assumed():
    links = ["allowed", "access", "skill", "job", "worth", "backing"]
    d = review(assume={g["id"]: links for g in review()["groups"]})
    assert d["headline"]["action"] == 0 and d["plan"]["chosen"] == d["plan"]["left_out"] == []
