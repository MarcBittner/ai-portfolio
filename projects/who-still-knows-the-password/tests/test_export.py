"""The file of the access review."""
import csv
import hashlib
import io

import pytest

from whoknows import closing, export, files


def review(choice="evening"):
    office = closing.Office()
    office.offboard("p01")
    office.choose("p01", "L1", choice)
    return export.build(office, "p01")


def parse(text):
    body = [line for line in text.splitlines() if not line.startswith("#")]
    return list(csv.DictReader(io.StringIO("\n".join(body))))


def test_top_lines_name_the_day_the_files_and_what_was_not_checked():
    top = [line for line in review().splitlines() if line.startswith("#")]
    assert "2026-12-18" in top[0]
    digest = hashlib.sha256((files.DATA / "roster.csv").read_bytes()).hexdigest()
    assert any("roster.csv" in line and digest in line for line in top)
    assert any("not checked" in line.lower() for line in top)


def test_every_row_has_owner_decision_and_proof():
    rows = parse(review())
    assert set(rows[0]) == {"system", "account", "account owner", "status on the roster", "decision", "note",
                            "who decided", "when", "proof", "people who knew it"}
    assert all(r["account owner"] and r["decision"] in {"keep", "remove", "change"} for r in rows)
    assert all(r["note"] for r in rows if r["decision"] != "keep")
    fax = next(r for r in rows if r["account"] == "urgentcare-fax")
    assert fax["decision"] == "change" and "Sofia" in fax["people who knew it"] and "not yet" in fax["note"]


def test_the_two_reads_are_in_the_proof():
    google = next(r for r in parse(review()) if r["system"] == "Google Workspace")
    assert "google_users.json" in google["proof"] and "second read" in google["proof"]


def test_a_removal_without_a_note_cannot_be_exported():
    office = closing.Office()
    office.offboard("p01")
    office.choose("p01", "L1", "now")
    rows = export.rows(office, "p01")
    next(r for r in rows if r["decision"] == "remove")["note"] = ""
    with pytest.raises(export.Incomplete):
        export.to_csv(office, rows)


def test_no_export_before_the_open_login_has_a_decision():
    office = closing.Office()
    office.offboard("p01")
    with pytest.raises(export.Incomplete):
        export.build(office, "p01")
