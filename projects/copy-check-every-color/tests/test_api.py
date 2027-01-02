from fastapi.testclient import TestClient

from colorcheck.app import app

client = TestClient(app)


def run(extra="Heather Grey"):
    return client.post("/api/check", json={"extra": extra}).json()


def approve(extra, checked):
    return client.post("/api/approve", json={"extra": extra, "checked": checked})


def test_health_and_page():
    assert client.get("/health").status_code == 200
    assert "Check the copy" in client.get("/").text


def test_the_verdict_counts_equal_the_pieces():
    r = run()
    pieces = [p for s in r["shops"] for p in s["pieces"]]
    assert len(pieces) == 15
    for verdict, n in r["counts"].items():
        assert n == sum(p["verdict"] == verdict for p in pieces)
    assert r["verdict"].startswith(f"{r['counts']['fine']} of 15 pieces may go live as written")


def test_the_color_choice_moves_the_lines_and_the_ai_text_stays():
    with_grey, without = run(), run(None)
    before = lambda r: [p["before"] for s in r["shops"] for p in s["pieces"]]
    assert before(with_grey) == before(without)
    assert with_grey["counts"]["fine"] < without["counts"]["fine"]
    assert with_grey["moved"].startswith("With Heather Grey:") and "none for the fabric" in with_grey["moved"]
    assert with_grey["pair"]["stopped"]["before"] != with_grey["pair"]["stopped"]["after"]
    assert without["pair"] is None


def test_a_removed_only_answer_becomes_a_to_do():
    r = run()
    assert r["sums"]["after"]["wrong"] == 0 and r["sums"]["before"]["wrong"] > 0
    assert any("No test for moisture" in t for t in r["todos"])
    assert sum(r["sums"]["after"].values()) == 6


def test_approval_records_lines_facts_and_the_feed():
    r = run()
    record = approve("Heather Grey", r["checked"]).json()
    assert len(record["lines"]) == 13 and record["held_out"][0]["id"] == "b-3"
    assert all(line["fact"] for line in record["lines"])
    title = record["feed"]["products"][0]["structured_title"]
    assert title["digital_source_type"] == "trained_algorithmic_media" and title["content"]


def test_approval_after_a_changed_color_is_refused():
    r = approve("Ash Grey", run()["checked"])
    assert r.status_code == 409 and "color" in r.json()["detail"]


def test_approval_of_a_changed_line_sheet_or_rule_is_refused():
    for key, change in (("lines", "a-2"), ("sheet", None), ("rules", "a")):
        checked = run()["checked"]
        if change:
            checked[key][change] = "tampered"
        else:
            checked[key] = "old"
        assert approve("Heather Grey", checked).status_code == 409


def test_an_unknown_color_is_refused():
    assert client.post("/api/check", json={"extra": "Pink"}).status_code == 422
    assert approve("Heather Grey", {}).status_code == 409


def test_the_count_on_the_page_is_the_count_of_the_code():
    from colorcheck import count
    assert client.get("/api/count").json() == count.run("heldout")
