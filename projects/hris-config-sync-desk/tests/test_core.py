import copy

import pytest

from hrissync import agent, engine, llm, mapping, vendors


@pytest.fixture(autouse=True)
def no_gateway(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)


def synced() -> engine.Workspace:
    ws = engine.Workspace()
    ws.run("hris")
    ws.run("payroll")
    return ws


def test_hris_run_refreshes_token_honours_retry_after_and_holds_bad_records():
    ws = engine.Workspace()
    r = ws.run("hris")
    assert (r["created"], r["held"], r["status"]) == (18, 2, "ok")
    log = "\n".join(r["log"])
    assert "401 token expired; refreshed token" in log
    assert "Retry-After 2s honoured" in log
    assert r["waited_s"] == 2
    assert set(ws.held) == {("hris", "E-1011"), ("hris", "E-1013")}
    assert "not a date" in ws.held[("hris", "E-1011")]["errors"][0]


def test_rerun_is_idempotent():
    ws = synced()
    again = ws.run("hris")
    assert (again["created"], again["updated"], again["unchanged"]) == (0, 0, 18)


def test_payroll_owns_only_salary_and_cannot_create():
    ws = synced()
    assert ws.store["E-1001"]["annual_salary_cents"] == 18_200_000
    assert ws.owner["E-1001"]["annual_salary_cents"] == "payroll"
    assert ws.owner["E-1001"]["title"] == "hris"
    assert "not allowed to create" in ws.held[("payroll", "E-1099")]["errors"][0]
    assert "E-1099" not in ws.store
    assert "ignored" not in ws.traces["E-1001"][-1]["detail"]


def test_backoff_on_5xx():
    ws = engine.Workspace()
    ws.run("hris")
    r = ws.run("payroll")
    assert r["waited_s"] == 3
    assert sum("backing off" in line for line in r["log"]) == 2


def test_gives_up_after_max_attempts_and_keeps_earlier_pages():
    ws = engine.Workspace()
    ws.vendors["hris"].faults = {(1, n): "503" for n in range(1, 10)}
    r = ws.run("hris")
    assert r["status"] == "failed"
    assert r["created"] == 8
    assert ws.health["hris"]["last_status"] == "failed"


def test_drift_fix_from_scripted_explain_passes_dry_run_and_syncs():
    ws = synced()
    held = ws.held[("payroll", "E-1012")]
    out = agent.explain_held(held, ws.configs["payroll"], use_model=False)
    assert out["source"].startswith("scripted")
    assert out["fix"]["config"]["fields"][1]["source"] == ["base_pay", "annual_base_pay"]
    dry = ws.dry_run("payroll", out["fix"]["config"])
    assert len(dry["fixed"]) == 7 and not dry["changed_good_records"]
    ws.replace_config("payroll", out["fix"]["config"], "test")
    r = ws.run("payroll")
    assert (r["updated"], r["unchanged"], r["held"]) == (7, 10, 3)


def test_model_pick_must_be_a_candidate(monkeypatch):
    ws = synced()
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Reply("FIELD=ssn\nAll good.", "fallback", "m", "small"))
    out = agent.explain_held(ws.held[("payroll", "E-1012")], ws.configs["payroll"])
    assert not out["model_pick"]
    assert out["fix"]["config"]["fields"][1]["source"][-1] == "annual_base_pay"
    assert "scripted name match" in out["source"]


def test_dry_run_flags_a_fix_that_changes_good_records():
    ws = synced()
    bad = copy.deepcopy(ws.configs["payroll"])
    bad["fields"][1]["source"] = ["annual_base_pay", "pay_cycle"]
    dry = ws.dry_run("payroll", bad)
    assert dry["changed_good_records"]


@pytest.mark.parametrize(
    ("t", "raw", "target", "want"),
    [
        ("date:%m/%d/%Y", "03/02/2026", "start_date", "2026-03-02"),
        ("dollars_to_cents", "$1,234.50", "annual_salary_cents", 123450),
        ("enum", "Full-time", "employment_type", "FULL_TIME"),
        ("name_first", "Novak, Lena", "first_name", "Lena"),
        ("name_last", "Lena Novak", "last_name", "Novak"),
    ],
)
def test_transforms(t, raw, target, want):
    assert mapping.transform(t, raw, target) == want


def test_transform_errors():
    for t, raw, target in [
        ("dollars_to_cents", "1.005", "annual_salary_cents"),
        ("enum", "seasonal", "employment_type"),
        ("name_first", "Wei", "first_name"),
        ("date:%Y-%m-%d", "2021-02-30", "start_date"),
    ]:
        with pytest.raises(mapping.MapError):
            mapping.transform(t, raw, target)


def test_parse_draft_is_lenient_on_layout_only():
    fields, problems = agent.parse_draft(
        '```\nemployee_id <- employeeNumber\nmanager_id <- null\nstart_date <- offer.startOn | date"%m/%d/%Y"\n'
        "annual_salary_cents <- offer.salary.amount | dollars_to_cents | multiply by 100\n"
        "employment_type <- offer.employmentType | enum: Full-time\nstatus <- if (x, y)\n```"
    )
    by = {f["target"]: f for f in fields}
    assert set(by) == {"employee_id", "start_date", "annual_salary_cents", "employment_type"}
    assert by["start_date"]["transform"] == "date:%m/%d/%Y"
    assert by["annual_salary_cents"]["transform"] == "dollars_to_cents"
    assert by["employment_type"]["transform"] == "enum"
    assert by["employee_id"]["transform"] is None
    assert any("not a plain field path" in p for p in problems)


def test_check_draft_rejects_bad_lines():
    checks = agent.check_draft(
        [
            {"target": "salary", "source": "x", "transform": "copy"},
            {"target": "email", "source": "candidate.missing", "transform": "lower"},
            {"target": "start_date", "source": "offer.startOn", "transform": "date:%Y-%m-%d"},
            {"target": "title", "source": "job.title", "transform": "rot13"},
        ],
        vendors.ATS_SAMPLE,
    )
    assert [c["ok"] for c in checks[:4]] == [False] * 4
    assert any(c["detail"].startswith("required field employee_id") for c in checks)


def test_draft_repair_keeps_passing_lines(monkeypatch):
    replies = iter(
        [
            "employee_id <- employeeNumber | trim\nfirst_name <- candidate.givenName | name_first\n"
            "last_name <- candidate.familyName | trim\nemail <- candidate.emailAddress | lower\n"
            "start_date <- offer.startOn | date:%m/%d/%Y",
            "first_name <- candidate.givenName | trim\nemail <- candidate.other | copy",
        ]
    )
    prompts = []

    def fake(system, prompt, **k):
        prompts.append(prompt)
        return llm.Reply(next(replies), "fallback", "m", "small")

    monkeypatch.setattr(llm, "chat", fake)
    d = agent.draft_connector(vendors.ATS_SAMPLE)
    assert len(d["attempts"]) == 2
    assert "Targets: first_name" in prompts[1]
    assert d["ready"]
    assert {f["target"]: f["source"] for f in d["config"]["fields"]}["email"] == "candidate.emailAddress"


def test_scripted_draft_is_ready_and_labelled():
    d = agent.draft_connector(vendors.ATS_SAMPLE, use_model=False)
    assert d["ready"] and d["attempts"][0]["source"].startswith("scripted")
    assert d["preview"][0]["annual_salary_cents"] == 14_600_000
    assert d["preview"][2]["employment_type"] == "CONTRACTOR"
