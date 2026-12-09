import copy

import pytest
from fastapi.testclient import TestClient

from consolelab import checks, evaluate, iam, llm, narrate
from consolelab.account import FAULTS, KINDS, build
from consolelab.api import app
from consolelab.diagnose import diagnose, validate

CASES = [(k, i) for k in KINDS for i in range(len(FAULTS[k]))]


@pytest.mark.parametrize("kind,seed", CASES)
def test_root_cause_is_the_injected_fault_and_fix_verifies(kind, seed):
    s = build(kind, seed)
    r = diagnose(s)
    assert r["root_cause"] == (s.fault or "none")
    assert r["verification"]["after_failing"] == 0
    assert r["problems"] == []
    assert bool(r["steps"]) == (s.fault is not None)


def test_ids_differ_per_seed():
    assert set(build("ssh_unreachable", 0).account["instances"]) != set(build("ssh_unreachable", 6).account["instances"])


def test_nacl_first_match_wins():
    rules = [{"num": 90, "egress": False, "proto": "tcp", "from": 22, "to": 22, "cidr": "0.0.0.0/0", "action": "deny"},
             {"num": 100, "egress": False, "proto": "-1", "from": 0, "to": 65535, "cidr": "0.0.0.0/0", "action": "allow"}]
    assert checks.nacl_verdict(rules, False, 22, "203.0.113.5") == (False, 90)
    assert checks.nacl_verdict(rules, False, 443, "203.0.113.5") == (True, 100)


def test_explicit_deny_beats_allow():
    role = {"policies": {"p": {"Statement": [{"Effect": "Allow", "Action": "s3:*", "Resource": "*"}]}}, "boundary": None}
    bucket = {"Statement": [{"Effect": "Deny", "Principal": "*", "Action": "s3:GetObject", "Resource": "*"}]}
    ds = iam.evaluate(role, bucket, "s3:GetObject", "arn:aws:s3:::b/k", {})
    assert [d.layer for d in ds if not d.allowed][0] == "explicit_deny"


def test_wildcard_and_case_insensitive_actions():
    assert iam._match("s3:Get*", "S3:GETOBJECT")
    assert not iam._match("s3:Put*", "s3:GetObject")


def test_bucket_arn_alone_does_not_cover_objects():
    s = build("s3_access_denied", 0)
    c = {x.id: x for x in checks.run(s.kind, s.account, s.task)}
    assert not c["identity"].ok and c["identity"].cause == "policy_missing_object_arn"


def test_public_policy_neutralised_when_bpa_on():
    s = build("public_bucket_audit", 0)
    a = copy.deepcopy(s.account)
    for k in a["buckets"][s.task["bucket"]]["bpa"]:
        a["buckets"][s.task["bucket"]]["bpa"][k] = True
    assert all(c.ok for c in checks.run(s.kind, a, s.task))


def test_validate_catches_invented_resource_and_unfixed_record():
    s = build("ssh_unreachable", 0)
    r = diagnose(s)
    r["steps"][0]["resource"] = "sg-deadbeef"
    r["verification"]["after_failing"] = 1
    probs = validate(r, s.account)
    assert any("unknown resource" in p for p in probs) and any("does not clear" in p for p in probs)


def test_fix_does_not_open_ssh_to_the_world():
    r = diagnose(build("ssh_unreachable", 4))
    assert "0.0.0.0/0" not in r["cli"].split("authorize-security-group-ingress")[1].splitlines()[0]


def test_narration_check_rejects_invented_id_and_number():
    s = build("ssh_unreachable", 0)
    r = diagnose(s)
    assert narrate.check("Open sg-00000000 now.", r, s.account)
    assert narrate.check("Wait 99 minutes.", r, s.account)
    assert narrate.check(narrate.offline(r), r, s.account) == ""


def test_note_falls_back_and_labels_when_model_text_is_bad(monkeypatch):
    s = build("ssh_unreachable", 1)
    r = diagnose(s)
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    bad = llm.Answer("Check sg-12345678 first.", "fallback", "fallback model", "qwen", 1)
    monkeypatch.setattr(llm, "chat", lambda *a, **k: bad)
    n = narrate.trainer_note(r, s.account)
    assert n["tier"] == "offline" and "rejected" in n["label"] and n["rejected"]


def test_note_keeps_good_model_text_and_tier(monkeypatch):
    s = build("ssh_unreachable", 2)
    r = diagnose(s)
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    good = llm.Answer("A route table decides whether a subnet is public.", "fallback", "fallback model", "qwen", 1)
    monkeypatch.setattr(llm, "chat", lambda *a, **k: good)
    n = narrate.trainer_note(r, s.account)
    assert n["tier"] == "fallback" and n["text"].startswith("A route table")


def test_eval_gate_passes():
    r = evaluate.run(3)
    assert r["passed"], r["rows"]
    assert {x["kind"] for x in r["rows"]} == set(KINDS)


def test_api_flow():
    c = TestClient(app)
    assert c.get("/health").json()["status"] == "ok"
    assert len(c.get("/api/scenarios").json()) == 4
    d = c.post("/api/scenarios/ssh_unreachable-0/diagnose").json()
    assert d["root_cause"] == "sg_wrong_cidr" and d["steps"] and d["verification"]["after_failing"] == 0
    h = c.post("/api/scenarios/ssh_unreachable-5/diagnose").json()
    assert h["healthy_control"] and not h["steps"]
    assert c.post("/api/scenarios/nope-1/diagnose").status_code == 404
    lines = [ln for ln in c.get("/api/dataset.jsonl").text.splitlines() if ln]
    assert len(lines) >= 12 and all('"steps"' in ln for ln in lines)
    assert c.get("/api/eval").json()["passed"]
    assert "Console walkthrough" in c.get("/").text


@pytest.mark.parametrize("sid,raw", [
    (("ssh_unreachable", 0), "4 Fix: Ensure tcp/22 rule in sg-ff84bca7 covers your IP range. Habit: Verify your security group rules."),
    (("private_s3_path", 0), "3 Fix: Associate rtb-db87aa19 with vpce-3a86d4da. Habit: Always check the association."),
    (("s3_access_denied", 1), "4 Fix: Update bucket policy to replace vpce-22ca6e5a with vpce-ec04f962. Remember to update endpoint IDs."),
])
def test_live_stray_counter_notes_are_grounded(monkeypatch, sid, raw):
    s = build(*sid)
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    monkeypatch.setattr(llm, "chat", lambda *a, **k: llm.Answer(raw, "fallback", "fallback model", "qwen", 1))
    narrate._cache.clear()
    n = narrate.trainer_note(diagnose(s), s.account)
    assert n["tier"] == "fallback" and n["text"] == narrate.clean(raw) and not n["text"][0].isdigit()


def test_prompt_labels_are_removed():
    assert narrate.clean("Word: Review\nTrainer note: Review the route table.") == "Review the route table."
    assert narrate.clean("Understood. Check the setting. Habit: Review it.") == "Check the setting. Review it."


def test_note_contradicting_the_nacl_fix_is_rejected():
    s = build("ssh_unreachable", 2)
    raw = "Fix: Lower the number of deny rule to bypass later allow rules."
    assert narrate.check(narrate.clean(raw), diagnose(s), s.account)


@pytest.mark.parametrize("raw", ["765", "305 fails because rule 90 deny is first.",
                                 "Three settings are enabled; turn off the last one to allow public policies."])
def test_ungrounded_notes_stay_rejected(raw):
    kind = ("ssh_unreachable", 2) if "rule 90" in raw else ("public_bucket_audit", 2)
    s = build(*kind)
    r = diagnose(s)
    assert narrate.check(narrate.clean(raw), r, s.account)
