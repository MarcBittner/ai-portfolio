from fixdesk import engine, sample


def test_floor_words_find_the_past_fix_with_its_safety_step():
    hits = engine.search(sample.NOTES, "capper", "lids going on skewed")["hits"]
    assert hits[0]["id"] == "N-101"
    assert hits[0]["safety"].startswith("Lock out")


def test_an_unknown_fault_is_not_answered_with_a_guess():
    assert engine.search(sample.NOTES, "labeler", "smoke from the motor cabinet")["hits"] == []


def test_a_fix_stays_on_its_machine():
    assert all(h["machine"] == "filler" for h in engine.search(sample.NOTES, "filler", "seals leaking, caps crooked")["hits"])


def test_a_dictated_note_is_sorted_and_the_gaps_are_asked():
    out = engine.structure("Labels were peeling off one side. Found the brush was worn flat. Swapped in a new brush.")
    assert out["fields"]["symptom"].startswith("Labels were peeling")
    assert "brush was worn" in out["fields"]["cause"]
    assert out["fields"]["fix"].startswith("Swapped")
    assert [m["field"] for m in out["missing"]] == ["check", "safety"]


def test_import_maps_columns_and_says_why_a_row_is_left_out():
    out = engine.import_orders(sample.CSV)
    assert len(out["notes"]) == 5
    assert [r["line"] for r in out["rejected"]] == [5, 6]
    assert "no work written" in out["rejected"][0]["why"]


def test_import_names_the_missing_column():
    assert engine.import_orders("Asset,Notes\nCapper,x")["error"] == "csv: no column found for symptom, fix"


def test_risk_flags_a_machine_one_person_holds():
    one = [n for n in sample.NOTES if n["machine"] == "capper" and n["who"] == "Tech A"]
    rows = {r["machine"]: r for r in engine.risk(one)}
    assert rows["capper"]["level"] == "one person"
    assert rows["packer"]["level"] == "nothing written"
