from pathlib import Path

from board_gov import evaluate, minutes, sheet


def test_eval_gate_passes_and_reports_real_misses():
    r = evaluate.run()
    assert r["passed"]
    assert r["metrics"]["item_recall"] < 1.0
    assert r["metrics"]["decision_precision"] < 1.0


def test_eval_can_fail(monkeypatch):
    monkeypatch.setattr(minutes, "extract", lambda *a, **k: {"items": [], "decisions": []})
    r = evaluate.run()
    assert not r["passed"] and not r["gate"]["item_recall"]


def test_eval_report_file_is_current():
    expected = evaluate.render(evaluate.run())
    report = Path(__file__).resolve().parents[1] / "eval-report.md"
    assert report.read_text() == expected


def test_sheet_all_probes_pass():
    r = sheet.run()
    bad = [p for p in r["probes"] if not p["pass"]]
    assert not bad and r["total"] >= 25


def test_sheet_can_fail(monkeypatch):
    from board_gov import store
    monkeypatch.setattr(store.Repo, "VISIBLE", "1 = 1")
    r = sheet.run()
    assert not r["passed"]
    failed = [p["probe"] for p in r["probes"] if not p["pass"]]
    assert any("Riverside meeting by guessed id" in f for f in failed)


def test_sql_every_tenant_table_has_rls_and_a_policy():
    sql = (Path(__file__).resolve().parents[1] / "supabase/migrations/0001_foundation.sql"
           ).read_text()
    tables = ["orgs", "memberships", "grants", "meetings", "lines", "items", "audit_log"]
    for t in tables:
        assert f"alter table public.{t} enable row level security" in sql
        assert f"on public.{t} for" in sql
    assert "grant all" not in sql.lower()
