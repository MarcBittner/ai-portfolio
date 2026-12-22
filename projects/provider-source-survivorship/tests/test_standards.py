from pathlib import Path

from provider_survivorship import standards

ROOT = Path(__file__).resolve().parents[1]


def test_vendor_sample_breaks_each_standard():
    findings = standards.check((ROOT / "src/provider_survivorship/vendor_change.sql").read_text())
    assert {f["rule"] for f in findings} == set(standards.RULES)


def test_findings_point_at_the_column_line():
    ddl = "CREATE TABLE t (\n  id INT PRIMARY KEY,\n  source_system INT, load_batch_id INT,\n  Bad INT\n);"
    assert [(f["rule"], f["line"]) for f in standards.check(ddl)] == [("naming", 4)]


def test_classification_comment_after_the_comma_counts():
    ddl = "CREATE TABLE t (\n id INT PRIMARY KEY,\n dob DATE, -- classification: PII\n source_system INT, load_batch_id INT\n);"
    assert standards.check(ddl) == []


def test_the_repo_ddl_passes():
    assert standards.main([str(ROOT / "ddl")]) == 0
