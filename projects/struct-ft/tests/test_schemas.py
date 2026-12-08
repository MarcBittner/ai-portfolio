import pytest

from structft import docs
from structft.schemas import SCHEMAS, validate


@pytest.mark.parametrize("kind", list(SCHEMAS))
def test_every_gold_record_is_valid(kind):
    golds = [d["gold"] for d in docs.generate(120, 3) if d["kind"] == kind]
    assert golds
    assert all(validate(kind, g) == [] for g in golds)


def test_schema_error_paths_and_required():
    errs = validate("invoice", {"invoice_number": "x", "total": "9"})
    paths = {e["path"] for e in errs}
    assert {"vendor", "invoice_date", "due_date", "currency", "line_items"} <= paths
    assert "invoice_number" in paths and "total" in paths


def test_additional_properties_named():
    g = dict(docs.generate(3, 1)[1]["gold"], extra=1)
    errs = validate("ticket", g)
    assert [e["path"] for e in errs] == ["extra"]


def test_rules_only_run_after_schema_passes():
    g = dict(next(d["gold"] for d in docs.generate(30, 2) if d["kind"] == "invoice"))
    g["total"] = g["total"] + 5
    assert [e["path"] for e in validate("invoice", g)] == ["total"]
    g["total"] = str(g["total"])
    assert validate("invoice", g)[0]["keyword"] == "type"


def test_job_salary_rule_flags_both_fields():
    g = dict(next(d["gold"] for d in docs.generate(30, 2) if d["kind"] == "job"))
    g["salary_min"], g["salary_max"] = g["salary_max"] + 1, g["salary_min"]
    assert {e["path"] for e in validate("job", g)} == {"salary_min", "salary_max"}


def test_due_before_invoice_date_flagged():
    g = dict(next(d["gold"] for d in docs.generate(30, 2) if d["kind"] == "invoice"))
    g["invoice_date"], g["due_date"] = "2026-06-30", "2026-06-01"
    assert {e["path"] for e in validate("invoice", g)} == {"invoice_date", "due_date"}
