import json

import pytest
from small import AGREEMENT, FILES, SAFE_HARBOR, SAFE_TERMS, TERMS, TF, workspace

from releasedesk import desk, feasibility
from releasedesk.sources import InputError

STUDY = {"min_patients": 1}


def check(ws, choices=None, **study):
    return desk.check(ws, choices or {}, {**STUDY, **study}, {})


def row(result, name):
    return next(f for f in result["findings"] if f["id"] == name)


def raw(ws, choices, **study):
    return desk.count(ws, choices, {**STUDY, **study})


def add(name, text):
    return {name: FILES[name] + text}


def test_clean_delivery_is_ready_and_the_count_matches_the_paper():
    result = check(workspace())
    assert result["state"] == "ready", [f for f in result["findings"] if f["state"] == "open"]
    got = raw(workspace(), {})
    # A eligible; D cannot tell; B, C, E, F out
    assert (got["eligible"], got["unknown"], got["total"]) == (1, 1, 6)
    assert got["steps"] == [6, 5, 4, 3, 2, 1]


def test_shift_keeps_every_interval_and_changes_every_date():
    out = desk.treat_all(workspace(), {})
    p, d, t = (out.tables[n][0] for n in ("patients", "diagnoses", "treatments"))
    assert d["diagnosis_date"] != "2025-03-01"
    from datetime import date
    assert (date.fromisoformat(t["start_date"]) - date.fromisoformat(d["diagnosis_date"])).days == 20
    assert p["zip"] == "03601"
    everything = json.dumps(out.tables)
    for secret in ("40010001", "Whitlock", "Anna", "Oncology"):
        assert secret not in everything


def test_deidentified_agreement_forces_the_date_choice():
    ws = workspace(agreement=SAFE_HARBOR, terms=SAFE_TERMS)
    year, offsets, amend = (raw(ws, {"dates": c}) for c in ("year", "offsets", "amend"))
    assert (year["eligible"], offsets["eligible"], amend["eligible"]) == (0, 1, 1)
    assert year["unknown"] > 0
    result = check(ws)
    assert result["choices"]["dates"] == "offsets" and result["state"] == "hold"
    assert row(result, "dates")["state"] == "open"
    # without the interval, blood and age-edge questions the quick way is enough
    easy = check(ws, treatment_days=None, lab_min=None, ecog_max=None)
    assert easy["choices"]["dates"] == "year" and easy["state"] == "ready"


def test_faster_legal_office_changes_the_advice():
    ws = workspace(agreement=SAFE_HARBOR, terms=SAFE_TERMS)
    assert desk.check(ws, {}, STUDY, {"legal_days": 2, "privacy_days": 9})["choices"]["dates"] == "amend"


def test_deidentified_output_has_no_dates_small_zips_or_very_old_ages():
    files = {**add("patients", "40010007,Gus,Oldacre,1930-01-01,M,60614\n"),
             **add("diagnoses", "40010007,C34.90,2025-03-01\n")}
    out = desk.treat_all(workspace(files=files, agreement=SAFE_HARBOR, terms=SAFE_TERMS), {"dates": "year"})
    first, old = out.tables["patients"][0], out.tables["patients"][-1]
    assert first["zip"] == "000" and out.tables["patients"][1]["zip"] == "606"
    assert first["birth_year"] == 1960 and old["birth_year"] is None and old["age_over_89"] is True
    assert out.tables["diagnoses"][0]["diagnosis_year"] == 2025
    assert "2025-0" not in json.dumps(out.tables)


def test_signing_the_side_letter_clears_the_hold():
    ws = workspace(agreement=SAFE_HARBOR, terms=SAFE_TERMS)
    ws.update(desk.sign(ws, {"dates": "offsets"}, "dates"))
    result = check(ws)
    assert result["state"] == "ready" and row(result, "dates")["state"] == "treated"


def test_silence_in_the_agreement_is_not_permission():
    ws = workspace(terms=TERMS.replace('note_types: {clause: "3.2", value: [progress, pathology]}\n', ""),
                   agreement=AGREEMENT.replace("3.2 Note types: progress, pathology.\n", ""))
    result = check(ws, {"notes": "include"})
    assert row(result, "note_permission")["state"] == "open"
    assert check(ws, {"notes": "leave_out"})["state"] == "ready"
    assert raw(ws, {"notes": "leave_out"})["eligible"] == 0
    ws.update(desk.sign(ws, {"notes": "include"}, "note_permission"))
    assert check(ws)["state"] == "ready"


def test_term_sheet_must_say_what_the_clause_says():
    for bad in (TERMS.replace("value: 30}", "value: 60}"), TERMS.replace('"4.2"', '"9.9"')):
        assert row(check(workspace(terms=bad)), "sheet")["state"] == "open"


def test_therapy_and_part_2_notes_never_leave_the_landing_zone():
    files = add("notes", "n7,40010001,psychotherapy,Oncology,2025-03-12,Private.\n"
                         "n8,40010001,progress,Recovery Clinic,2025-03-12,Private.\n")
    ws = workspace(files=files)
    assert row(check(ws), "note_excluded")["state"] == "treated"
    assert len(desk.treat_all(ws, {}).tables["notes"]) == 6


def test_cut_off_file_can_only_be_sent_again():
    ws = workspace()
    ws["files"] = {**FILES, "labs": FILES["labs"][:200]}
    result = check(ws)
    assert row(result, "transfer")["state"] == "open" and row(result, "transfer")["kind"] == "resend"
    assert desk.release(ws, {}, STUDY, {}, {})["status"] == "hold"


def test_identifiers_the_hospital_had_to_remove_are_not_quietly_dropped():
    agreement = AGREEMENT.replace("removed in the landing zone", "removed by the hospital")
    terms = TERMS.replace("deidentified_by: {clause: \"2.2\", value: landing_zone}",
                          "deidentified_by: {clause: \"2.2\", value: hospital}")
    found = row(check(workspace(agreement=agreement, terms=terms)), "columns")
    assert found["state"] == "open" and found["kind"] == "resend"


def test_extra_column_is_dropped_and_reported():
    patients = "\n".join(f"{line},{'phone' if i == 0 else '312-555-0100'}"
                         for i, line in enumerate(FILES["patients"].splitlines()))
    ws = workspace(files={"patients": patients})
    assert row(check(ws), "columns")["state"] == "treated"
    assert "555" not in json.dumps(desk.treat_all(ws, {}).tables)


def test_grams_per_litre_under_the_wrong_label_do_not_pass_by_accident():
    # 85 g/L is 8.5 g/dL, below 9. Read as sent it would pass.
    ws = workspace(files={"labs": FILES["labs"].replace("40010001,HGB,12.0,g/dL", "40010001,HGB,85,g/dL")})
    assert row(check(ws), "units")["state"] == "treated"
    assert raw(ws, {"units": "convert"})["eligible"] == 0
    left_out = raw(ws, {"units": "leave_out"})
    assert (left_out["eligible"], left_out["unknown"]) == (0, 2)


def test_rows_without_a_patient_or_with_a_bad_date_are_held_back():
    files = {**add("notes", "n9,49999999,progress,Oncology,2025-03-12,Who is this? ECOG 1.\n"),
             **add("diagnoses", "40010001,C34.11,2025-02-30\n")}
    out = desk.treat_all(workspace(files=files), {})
    assert len(out.tables["notes"]) == 6 and len(out.tables["diagnoses"]) == 6
    assert out.held["notes"] == 1 and out.held["diagnoses"] == 1


def test_a_record_number_shared_by_two_people_is_held_back():
    ws = workspace(files=add("patients", "40010001,Other,Person,1980-01-01,M,60614\n"))
    assert raw(ws, {})["total"] == 5


def test_release_stops_on_a_survivor_then_recovers():
    files = add("notes", "n7,40010001,progress,Oncology,2025-03-13,Scan: Wh1tlock improving.\n")
    ws = workspace(files=files)
    stopped = desk.release(ws, {}, STUDY, {}, {})
    assert stopped["status"] == "stopped" and "record" not in stopped
    assert [s["note"] for s in stopped["survivors"]] == ["n7"]
    assert "Wh1tlock" not in json.dumps(stopped)
    done = desk.release(ws, {}, STUDY, {}, {"n7": "mask"})
    assert done["status"] == "released" and done["record"]["rows"]["notes"]["cleared"] == 7
    out = desk.release(ws, {}, STUDY, {}, {"n7": "quarantine"})
    assert out["record"]["rows"]["notes"] == {"received": 7, "cleared": 6, "held_back": 1}


def test_release_refuses_while_terraform_is_wrong_and_accepts_the_fix():
    ws = workspace(terraform=TF.replace("days = 21", "days = 90"))
    assert desk.release(ws, {}, STUDY, {}, {})["status"] == "hold"
    ws["terraform"] = desk.apply_terraform(ws)["terraform"]
    assert desk.release(ws, {}, STUDY, {}, {})["status"] == "released"


def test_same_input_gives_the_same_output_hashes():
    a, b = (desk.release(workspace(), {}, STUDY, {}, {})["record"] for _ in range(2))
    assert a["outputs"] == b["outputs"] and a["inputs"] == b["inputs"]


def test_small_groups_cannot_be_read_or_subtracted():
    shown = feasibility.publish({"total": 60, "steps": [60, 57, 40, 33], "eligible": 33, "unknown": 20}, 11)
    # 3 left at the first step and 7 at the last: both would show a group under 11
    assert shown["steps"] == [60, None, None, 33]
    # excluded would be 7, so neither neighbour may give it away
    assert (shown["eligible"], shown["unknown"]) == (33, None)
    small = feasibility.publish({"total": 6, "steps": [6, 5, 1], "eligible": 1, "unknown": 1}, 11)
    assert small["total"] is None and small["eligible"] is None and set(small["steps"]) == {None}


@pytest.mark.parametrize("change", [
    {"terms": "a: [1"}, {"terms": "- 1"}, {"terms": "a: &x [1]\nb: *x"}, {"manifest": "files: 3"},
    {"files": {"patients": ""}}, {"files": {"patients": "name\nx\n"}}, {"terraform": "{{"},
    {"terms": TERMS.replace("value: 30}", "value: soon}")},
])
def test_broken_input_is_named_not_crashed_on(change):
    with pytest.raises(InputError):
        check(workspace(**change))


def test_a_signed_limit_missing_from_the_sheet_is_not_replaced_by_our_own():
    # 14 days are signed. Without the term, the house rule of 30 days would wave the bucket through.
    ws = workspace(agreement=AGREEMENT.replace("thirty (30)", "14"),
                   terms="\n".join(t for t in TERMS.split("\n") if not t.startswith("raw_retention_days")))
    result = check(ws)
    assert result["state"] == "hold"
    assert "4.2" in row(result, "sheet")["found"] and "raw_retention_days" in row(result, "sheet")["found"]


def test_part_2_rows_stay_out_of_every_table_that_names_the_department():
    lines = FILES["labs"].strip().split("\n")
    labs = "\n".join([lines[0] + ",department", lines[1] + ",Recovery Clinic", *(x + ",Oncology" for x in lines[2:])])
    ws = workspace(files={"labs": labs})
    assert len(desk.treat_all(ws, {}).tables["labs"]) == 7
    found = row(check(ws), "note_excluded")
    assert found["state"] == "treated" and "1 row in labs.csv" in found["found"]


def test_a_stopped_note_can_be_read_without_the_identifier():
    notes = FILES["notes"].replace("n4,40010004,progress,Oncology,2025-03-12,Feeling better.",
                                   "n4,40010004,progress,Oncology,2025-03-12,Fa1kner feels better.")
    out = desk.release(workspace(files={"notes": notes}), {}, STUDY, {}, {})
    assert out["status"] == "stopped"
    assert out["survivors"][0]["text"] == "F•••••r feels better."


def test_a_release_shows_what_cleaning_did():
    out = desk.release(workspace(), {}, STUDY, {}, {})
    pairs = {p["note"]: p for p in out["sample"]}
    assert "Whitlock" in pairs["n1"]["sent"] and "Whitlock" not in pairs["n1"]["cleaned"]
    assert "[NAME]" in pairs["n1"]["cleaned"] and "ECOG 1" in pairs["n1"]["cleaned"]
    assert len(out["sample"]) <= 3


def test_drafts_are_sentences_a_hospital_can_act_on():
    patients = "\n".join(f"{line},{'phone' if i == 0 else '312-555-0100'}"
                         for i, line in enumerate(FILES["patients"].splitlines()))
    drafts = {m["to"]: m["body"] for m in check(workspace(files={"patients": patients}))["messages"]}
    assert "Please stop sending these columns: phone in patients.csv" in drafts["Test Hospital, IT"]
    assert "312-555" not in json.dumps(drafts)


def test_two_hidden_groups_of_ten_cannot_be_worked_out_from_their_sum():
    # 100 patients, 80 cannot tell. The other two add up to 20, and both under 11 can only be 10 and 10.
    shown = feasibility.publish({"total": 100, "steps": [100, 90, 10], "eligible": 10, "unknown": 80}, 11)
    assert (shown["eligible"], shown["unknown"], shown["excluded"]) == (None, None, None)
