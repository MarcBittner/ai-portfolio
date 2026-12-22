"""One test per fault found in review: each names what went wrong on the live page."""
import json
import random

import pytest
from conftest import CFG, csv_bytes
from fastapi.testclient import TestClient

from leeway import adapter, ask, build, cli, criteria, engine, gate, learn, report, server, upload


def rows(n_yes, n_no=0, ctype="easy", year=2025):
    return [{"id": f"{ctype}{year}{i}", "type": ctype, "approve": i < n_yes, "has_facts": True, "facts": "x" * 30, "attrs": {}, "year": year, "rationale": "x"}
            for i in range(n_yes + n_no)]


def easy_map():
    """A kind the experts nearly always approve, so approving every case passes by itself."""
    train, test = rows(98, 2, year=2024), rows(95, 1)
    return engine.build_map(train, test, engine.find_rules(train, CFG, {}, {}), CFG, {})


def test_approve_every_case_is_never_counted_as_run_alone():
    r = gate.judge(gate.APPROVE_ALL, rows(95, 1), lambda c: set(), 0.9, 0.95, None, offer_every=False)
    assert r["verdict"] != "run_alone"
    m = easy_map()
    assert [t["type"] for t in m["types"] if t["approve_every_case"]] == ["easy"]
    assert m["counts"]["run_alone"] == 0 and m["alone_cases"] == 0
    assert m["types"][0]["verdict"] == "no_ai" and m["counts"]["no_ai"] == 1 and m["no_ai_cases"] == 96


def test_every_export_keeps_it_apart():
    m = easy_map()
    assert "Approve without review: no AI needed" in report.page(m)
    assert "<b>0</b> case types have earned" in report.page(m)
    assert "verdict: no_ai" in report.rules_yaml(m) and "run_alone" not in report.rules_yaml(m)
    assert report.lock(m)["easy"]["verdict"] == "no_ai"
    book = report.runbook(m)
    assert "Nothing. No case type has earned it." in book.split("## Approve without review")[0]
    assert "- easy:" in book.split("## Approve without review")[1]
    assert "run_alone" not in report.evalset(m)


def green(holds_no=True):
    """A green kind whose rule reads "NO or not stated" twice: the shape that approved an empty request."""
    rule = {"paths": [{"when": [{"condition": "fraud=yes", "holds": not holds_no}, {"condition": "@channel=phone", "holds": False}]}]}
    crit = [{"key": "fraud", "question": "Fraud?"}, {"key": "other", "question": "Other?"}]
    return {"attributes": ["channel", "region"], "types": [{"type": "T", "verdict": "run_alone", "why": "", "approve_every_case": False, "rule": rule, "criteria": crit}]}


@pytest.mark.parametrize("answers,attrs,why", [
    ({}, {}, "Missing or unknown"),
    ({}, {"channel": "web"}, "fraud"),
    ({"fraud": "no"}, {}, "@channel"),
    ({"fraud": "unknown"}, {"channel": "web"}, "fraud"),
    ({"fruad": "no", "fraud": "no"}, {"channel": "web"}, "fruad"),
    ({"fraud": "no", "deny": "yes"}, {"channel": "web"}, "deny"),
    ({"fraud": "nope"}, {"channel": "web"}, "yes, no or unknown"),
    ({"fraud": "no", "other": "maybe"}, {"channel": "web"}, "other"),
    ({"fraud": "no"}, {"channel": "web", "chanel": "web"}, "chanel"),
])
def test_a_missing_unknown_or_misspelled_answer_goes_to_a_person(answers, attrs, why):
    r = gate.check_case(green(), "T", answers, attrs)
    assert r["action"] == "route_to_person" and why in r["why"], r


def test_a_fully_answered_case_still_matches():
    assert gate.check_case(green(), "T", {"fraud": "no"}, {"channel": "web"})["action"] == "approve"
    assert gate.check_case(green(), "T", {"fraud": "yes"}, {"channel": "web"})["action"] == "route_to_person"


def test_a_kind_approved_without_a_rule_says_so_and_still_refuses_noise():
    m = easy_map()
    r = gate.check_case(m, "easy", {}, {})
    assert r["action"] == "approve" and "without a rule" in r["why"] and "tested rule" not in r["why"]
    assert gate.check_case(m, "easy", {"fraud": "yes"}, {})["action"] == "route_to_person"


def test_not_yet_better_is_said_about_the_right_cases():
    have = {c: {"a=yes"} for c in [r["id"] for r in rows(50)]}
    test = rows(50) + rows(45, 5, ctype="rest")
    r = gate.judge({"paths": [{"when": [{"condition": "a=yes", "holds": True}]}]}, test, lambda c: have.get(c["id"], set()), 0.9, 0.95, None, offer_every=False)
    assert r["verdict"] == "suggest" and r["left_out"] == {"n": 50, "approved": 45}
    assert "Approving all 100 cases with facts is right 95.0%" in r["why"] and "on the same cases" not in r["why"]
    assert "leaves out were approved 45 times (90.0%), against 100.0%" in r["why"]


def test_a_negation_stays_on_its_word():
    assert "no_photos" in criteria.tokens("No photos attached.") and "photos" not in criteria.tokens("No photos attached.")
    assert "not_covered" in criteria.tokens("It is not covered") and "without_receipt" in criteria.tokens("without a receipt")


HEAD = ["case_id", "case_type", "decided_at", "decision", "facts"]


def export(dates, decisions=None, head=HEAD):
    return csv_bytes([head] + [[f"c{i}", "K", d, (decisions or ["approve", "deny"])[i % len(decisions or [1, 2])], f"Facts number {i} for this case."]
                               for i, d in enumerate(dates)])


def test_us_dates_are_ordered_as_dates_not_text():
    dates = [f"{m:02d}/{d:02d}/{y}" for y in (2024, 2025) for m in range(1, 13) for d in (5, 20)]
    train, test, info = upload.parse(export(dates))
    assert max(c["date"] for c in train) <= min(c["date"] for c in test) and test[0]["date"].startswith("2025")
    assert info["split"].endswith("2025-12-20)")


@pytest.mark.parametrize("dates,message", [
    (["03/04/2025", "05/06/2025"], "read two ways"),
    (["13/01/2025", "01/13/2025"], "mix day-first"),
    (["2025-01-01", "last Tuesday"], "cannot be read"),
    (["2025-01-01", ""], "have no date"),
    (["2025-02-30", "2025-01-01"], "cannot be read"),
])
def test_dates_that_cannot_be_trusted_are_refused(dates, message):
    with pytest.raises(upload.BadFile, match=message):
        upload.parse(export(dates))


def test_the_person_can_settle_the_order():
    train, test, _ = upload.parse(export(["03/04/2025", "05/02/2025"]), {"date_order": "dmy"})
    assert [c["date"] for c in train + test] == ["2025-02-05", "2025-04-03"]
    assert upload.preview(export(["03/04/2025"]))["date"]["ask"]


def test_unknown_decision_words_are_asked_about_not_counted_as_denied():
    data = export(["2025-01-01"] * 8, ["Approved in part", "Settled", "approve", "deny"])
    with pytest.raises(upload.BadFile, match="'Approved in part' \\(2 rows\\)"):
        upload.parse(data)
    shown = {d["value"]: d["suggest"] for d in upload.preview(data)["decisions"]}
    assert shown == {"Approved in part": "", "Settled": "", "approve": "approve", "deny": "deny"}
    train, test, info = upload.parse(data, {"decisions": {"Approved in part": "approve", "Settled": "skip"}})
    assert info["used"] == 6 and info["left_out"] == 2 and sum(c["approve"] for c in train + test) == 4


def test_columns_can_be_picked():
    head = ["Ref", "Line", "Closed", "Result given", "Story"]
    data = export(["2025-01-01", "2025-02-01"], head=head)
    with pytest.raises(upload.BadFile, match="Missing columns"):
        upload.parse(data)
    pick = {"columns": {"type": "Line", "decision": "Result given", "facts": "Story", "date": "Closed", "id": "Ref"}}
    assert upload.parse(data, pick)[2]["used"] == 2
    with pytest.raises(upload.BadFile, match="three different"):
        upload.parse(data, {"columns": {"type": "Line", "decision": "Line", "facts": "Story"}})


def test_an_answered_question_is_replayed_on_its_answers_not_on_phrases():
    test = rows(60)
    have = {c["id"]: ({"tried=yes"} if i < 45 else set()) for i, c in enumerate(test)}
    proposal = {"question": "q", "key": "tried", "answer": "yes", "phrases": [], "effect": "require", "note": ""}
    r = ask.replay(test, lambda c: have[c["id"]], gate.APPROVE_ALL, proposal, 0.9, 0.95, None, {"tried": "Tried first?"})
    assert r["matched_by"] == "labels" and r["after"]["covered"] == 45 and r["lost_right"] == 15 and not r["halves_coverage"]
    lost = ask.replay(test, lambda c: have[c["id"]], gate.APPROVE_ALL, {**proposal, "key": "", "phrases": ["nowhere at all"]}, 0.9, 0.95, None, {"tried": "Tried?"})
    assert lost["matched_by"] == "phrases" and lost["halves_coverage"] and lost["lost_right"] == 60


@pytest.fixture
def client(artifacts, tmp_path, monkeypatch):
    monkeypatch.setattr(server, "STATE", tmp_path)
    with TestClient(server.create_app(artifacts)) as c:
        yield c


def test_upload_preview_then_score_over_http(client):
    data = export([f"{m:02d}/{d:02d}/2025" for m in range(1, 13) for d in (5, 20)], ["Settled", "deny"])
    seen = client.post("/api/upload/preview", files={"file": ("x.csv", data)}).json()
    assert seen["columns"]["type"] == "case_type" and seen["decisions"][0]["suggest"] in ("", "deny")
    assert client.post("/api/upload", files={"file": ("x.csv", data)}).status_code == 422
    r = client.post("/api/upload", files={"file": ("x.csv", data)}, data={"choices": json.dumps({"decisions": {"Settled": "approve"}})})
    assert r.status_code == 200, r.text
    assert "rule_text" in r.json()["map"]["types"][0]
    assert client.post("/api/upload", files={"file": ("x.csv", data)}, data={"choices": "{"}).status_code == 422


def test_mcp_reply_is_typed_and_a_bad_dataset_names_the_good_ones(client):
    def call(args):
        body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "check_case", "arguments": args}}
        return client.post("/mcp/", json=body, headers={"accept": "application/json, text/event-stream"}).json()["result"]

    assert call({"case_type": "clean", "answers": {}})["structuredContent"]["action"] == "route_to_person"
    bad = call({"case_type": "clean", "dataset": "nope"})
    assert bad["isError"] and "dmhc" in bad["content"][0]["text"]


def test_the_release_gate_works_with_no_kind_earned(tmp_path):
    """The gate still has something to guard when the only automatic approvals need no AI."""
    out = tmp_path / "dmhc"
    out.mkdir()
    cfg = build.paths(build.ROOT / "adapters" / "dmhc.yaml")[0]
    train, test = rows(98, 2, year=2024), rows(95, 1)
    adapter.write(out / "train.jsonl", train)
    adapter.write(out / "test.jsonl", test)
    (out / "ingest.json").write_text("{}")
    (out / "rules.json").write_text(json.dumps(build.learn_step(out, cfg, tmp_path)))
    (out / "rules.lock").write_text(json.dumps(report.lock(build.map_step(out, cfg, tmp_path))))
    args = ["gate", "-c", str(build.ROOT / "adapters" / "dmhc.yaml"), "--out", str(tmp_path)]
    assert cli.main(args) == 0
    adapter.write(out / "test.jsonl", rows(70, 26))
    assert cli.main(args) == 1


def test_a_shortened_rule_is_true_of_exactly_the_same_cases():
    def p(*conditions):
        return {"when": [{"condition": c, "holds": h} for c, h in conditions], "train_n": 10, "train_approved": 9}

    rng = random.Random(5)
    names = ["a=yes", "b=yes", "c=yes", "d=yes"]
    for _ in range(400):
        paths = [p(*[(n, rng.random() < 0.5) for n in rng.sample(names, rng.randint(1, 3))]) for _ in range(rng.randint(1, 4))]
        short = learn.simplify(paths)
        for bits in range(16):
            have = {n for i, n in enumerate(names) if bits >> i & 1}
            assert learn.approves({"paths": short}, have) == learn.approves({"paths": paths}, have), (paths, short)
    weight = [p(("tried=yes", False), ("bmi=yes", True)), p(("tried=yes", True), ("bmi=yes", False), ("ill=yes", False)),
              p(("tried=yes", True), ("bmi=yes", False), ("ill=yes", True)), p(("tried=yes", True), ("bmi=yes", True))]
    assert [x["when"] for x in learn.simplify(weight)] == [[{"condition": "bmi=yes", "holds": True}], [{"condition": "tried=yes", "holds": True}]]
