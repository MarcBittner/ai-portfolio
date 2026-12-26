import copy

import pytest
from fastapi.testclient import TestClient

from exhibitcheck import judge, memo, sample
from exhibitcheck.main import app

client = TestClient(app)


def run(m):
    r = client.post("/api/check", json=m)
    assert r.status_code == 200, r.text
    return r.json()


def fix_all(m, r):
    m = copy.deepcopy(m)
    for x, e in zip(m["entries"], r["entries"], strict=True):
        if e["fix"]:
            x["call"] = e["fix"]["call"]
            for side in ("ours", "theirs"):
                if side in e["fix"]:
                    x[side]["lines"] = e["fix"][side]
    for i in r["missing"]:
        p = next(p for p in r["passages"] if p["id"] == i)
        m["entries"].append({"id": f"{len(m['entries']) + 1}", "what": "Plans a route.", "call": "copied",
                             "ours": {"file": p["ours"]["file"], "lines": p["ours"]["whole"]},
                             "theirs": {"file": p["theirs"]["file"], "lines": p["theirs"]["whole"]}})
    return m


def test_the_sample_has_one_of_each_mistake():
    r = run(sample.matter())
    assert [e["status"] for e in r["entries"]] == ["narrow", "holds", "remove", "remove", "remove", "remove", "restore"]
    assert [e["finding"] for e in r["entries"]] == ["stands", "stands", "before", "public", "public", "thin", "stands"]
    assert r["open"] == {"calls": 6, "missing": 2, "words": 0, "wording": 0}


def test_the_sample_line_account_counted_by_hand():
    # public: queue 30 + status 14 + cache 25; before: distance 10; thin: record 20
    # left: scoring 15, overtime 14, slot 18, polish 18, rush hour 3
    r = run(sample.matter())
    assert r["totals"] == {"accused": 229, "matched": 167, "public": 69, "before": 10, "thin": 20, "left": 68}


def test_following_the_advice_closes_every_point():
    m = sample.matter()
    fixed = fix_all(m, run(m))
    r = run(fixed)
    assert r["open"] == {"calls": 0, "missing": 0, "words": 0, "wording": 0}
    text = client.post("/api/memo", json=fixed).json()["text"]
    assert "No open points." in text and "OPEN" not in text


def test_an_earlier_access_date_does_not_save_the_older_code():
    m = sample.matter() | {"access": ""}
    assert run(m)["entries"][2]["finding"] == "before"
    m["ours"][[f["name"] for f in m["ours"]].index("Distance.java")]["dates"] = "2020-01-07"
    assert run(m)["entries"][2]["finding"] == "stands"
    assert run(m | {"access": "2022-03-14"})["entries"][2]["finding"] == "before"


def test_switching_a_source_off_changes_the_call():
    m = sample.matter()
    m["public"][0]["on"] = False
    r = run(m)
    assert r["entries"][3]["finding"] == "stands"
    assert r["totals"]["public"] < 69


def test_memo_as_rebuttal_keeps_missed_code_for_counsel():
    text = client.post("/api/memo", json=sample.matter() | {"whose": "other"}).json()["text"]
    body, private = text.split("FOR COUNSEL ONLY")
    assert "RouteBuilder" not in body and "RouteBuilder" in private
    assert "Entries that do not support copying: 4" in body


def test_memo_marks_what_is_open():
    m = sample.matter()
    m["entries"][1]["what"] = ""
    m["entries"][0]["what"] = "They stole this."
    text = client.post("/api/memo", json=m).json()["text"]
    assert text.splitlines()[1] == "DRAFT. 10 open points, listed at the end."
    assert memo.NEEDS_WORDS in text and '"stole" is a conclusion for the court' in text


@pytest.mark.parametrize("change,says", [
    ({"language": "cobol"}, "language"),
    ({"min_run": 2}, "min_run"),
    ({"access": "yesterday"}, "first access"),
    ({"access": "12022-03-14"}, "first access"),
    ({"access": "2022-02-30"}, "first access"),
    ({"ours": [{"name": "A", "text": "x", "dates": "2021-13-01"}]}, "dates of A"),
    ({"ours": [{"name": "A" * 230, "text": "x"}]}, "A file name on our side is too long. The limit is 200 characters."),
    ({"public": [{"name": str(n), "text": "x"} for n in range(61)]}, "too many public sources. The limit is 60."),
    ({"ours": [{"name": "A", "text": "x", "dates": "last year"}]}, "dates of A"),
    ({"ours": [{"name": "A", "text": "x"}, {"name": "A", "text": "y"}]}, "two files called A"),
    ({"ours": [{"name": "A", "text": "x" * 250_001}]}, "too much code"),
    ({"entries": [{"id": "1", "ours": {"file": "A", "lines": [9, 2]}, "theirs": {"file": "B", "lines": [1, 2]},
                   "call": "copied"}]}, "first line"),
])
def test_wrong_input_is_named(change, says):
    r = client.post("/api/check", json=sample.matter() | change)
    assert r.status_code == 422 and says in r.json()["detail"]


def test_empty_matter_and_unknown_files():
    empty = {"language": "java", "ours": [], "theirs": []}
    assert run(empty)["totals"]["accused"] == 0
    assert "No open points" in client.post("/api/memo", json=empty).json()["text"]
    r = run(empty | {"entries": [{"id": "1", "ours": {"file": "gone", "lines": [1, 2]},
                                  "theirs": {"file": "gone", "lines": [1, 2]}, "call": "copied"}]})
    assert r["entries"][0]["finding"] == "nothing"


def test_too_large_and_unknown_addresses():
    assert client.post("/api/check", content=b"x" * 3_000_001).status_code == 413
    assert client.get("/api/none").status_code == 404
    assert client.get("/exhibit.csv").status_code == 404
    r = client.get("/api/sample")
    assert r.headers["cache-control"] == "private, no-store"


def test_large_input_stays_quick():
    import time
    unit = "int f{0}(int a) {{ int b = a * {0}; if (b > {0}7) {{ return b - {0}; }} return g(b, a, {0}); }}\n"
    text = "".join(unit.format(n) for n in range(1500))
    m = {"language": "java", "ours": [{"name": "A", "text": text, "dates": ""}],
         "theirs": [{"name": "B", "text": text, "dates": ""}], "public": [{"name": "C", "text": text}]}
    start = time.time()
    run(m)
    assert time.time() - start < 20


def test_judge_does_not_change_its_input():
    m = sample.matter()
    before = copy.deepcopy(m)
    judge.check(m)
    assert m == before


def test_a_wide_entry_is_asked_about_its_width():
    e = run(sample.matter())["entries"][0]
    assert e["question"] == "You cite 52 of our lines. How many of them match?"
    assert e["answer"].startswith("Only lines 24 to 38.")


def test_three_full_sides_of_code_are_accepted_and_more_signs_are_refused():
    full = "x += 1; // the note goes on here\n" * 7_500
    m = {"language": "java", **{side: [{"name": "A", "text": full}] for side in ("ours", "theirs", "public")}}
    assert run(m)["passages"]
    for side in ("ours", "theirs", "public"):
        r = client.post("/api/check", json=m | {side: [{"name": "A", "text": "x=1;" * 60_000}]})
        assert r.status_code == 413 and "60,000 names, numbers and signs" in r.json()["detail"]
