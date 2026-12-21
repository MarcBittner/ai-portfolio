from plrl import evals
from plrl import pipeline as P
from plrl.data import CASES, PROMPTS

V2 = PROMPTS["v2"]["text"]


def ev(version, preset, outage=False):
    return evals.run_eval(PROMPTS[version]["text"], P.PRESETS[preset], outage)


def test_runs_repeat_exactly():
    assert ev("v2", "resilient")["rows"] == ev("v2", "resilient")["rows"]


def test_naive_ships_invalid_output_that_validation_catches():
    naive, guarded = ev("v2", "naive"), ev("v2", "validated")
    assert naive["valid_rate"] < 0.7 < 0.95 <= guarded["valid_rate"]
    assert any(r["ok"] and not r["valid"] for r in naive["rows"])
    assert not any(r["ok"] and not r["valid"] for r in guarded["rows"])


def test_prose_wrapped_json_needs_the_lenient_parser():
    raw = 'Sure!\n```json\n{"category": "access", "priority": "p3", "employee_email": "ana.ruiz@acme.test"}\n```'
    assert P.parse(raw, P.Config(lenient_parse=False))[0] is None
    assert P.parse(raw, P.Config())[0]["category"] == "access"


def test_unknown_employee_is_rejected_by_the_directory_tool():
    bad = {"category": "access", "priority": "p3", "employee_email": "ghost@acme.test"}
    assert "lookup_employee" in P.check(bad, P.Config())
    assert P.check(bad, P.Config(verify_employee=False)) == ""


def test_retry_recovers_a_request_the_first_attempt_lost():
    retried = [c for c in CASES if not P.run(V2, c[1], c[0], P.PRESETS["naive"]).ok and P.run(V2, c[1], c[0], P.PRESETS["validated"]).ok]
    assert retried


def test_outage_breaker_and_fallback():
    down_validated = ev("v2", "validated", outage=True)
    assert down_validated["rejected"] == down_validated["n"]
    down = ev("v2", "resilient", outage=True)
    assert down["rejected"] == 0 and down["fallback_share"] == 1.0
    no_breaker = evals.run_eval(V2, P.Config(breaker=False), outage=True)
    assert down["mean_attempts"] < no_breaker["mean_attempts"]


def test_breaker_opens_after_three_failures_and_recovers_on_cooldown():
    b = P.Breaker()
    for _ in range(3):
        assert b.allow()
        b.record(False)
    assert [b.allow() for _ in range(5)] == [False] * 4 + [True]


def test_gate_passes_the_better_prompt_and_blocks_the_one_that_drops_a_category():
    base = ev("v1", "resilient")
    assert evals.gate(base, ev("v2", "resilient"))["passed"]
    g = evals.gate(base, ev("v3", "resilient"))
    assert not g["passed"] and any("'security' recall" in r for r in g["reasons"]) and g["broken"]


def test_cli_exit_codes(capsys):
    assert evals.main(["v2"]) == 0
    assert evals.main(["v3"]) == 1
    assert "BLOCKED" in capsys.readouterr().out
    assert evals.main([]) == 2


def test_sample_with_trailing_full_stop_resolves_to_a_real_employee():
    from plrl.data import SAMPLES
    from plrl.model import email_in

    assert email_in(SAMPLES[0]) == "ben.okoye@acme.test"
    r = P.run(V2, SAMPLES[0], "s0", P.PRESETS["resilient"])
    assert r.ok and r.ticket["employee_email"] == "ben.okoye@acme.test"
