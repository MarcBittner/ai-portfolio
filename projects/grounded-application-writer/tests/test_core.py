from appwriter.checker import check_sentence, check_text
from appwriter.evaluate import gate, load_baseline, run, run_all
from appwriter.jobs import JOBS
from appwriter.ledger import START, Ledger
from appwriter.mapper import map_posting, split_requirements
from appwriter.writer import answer_lines, build_prompt, cost_credits, generate, offline_lines


def test_split_requirements_bullets():
    reqs = split_requirements(JOBS["founding"]["text"])
    assert len(reqs) == 7 and reqs[0].startswith("Ship features")


def test_every_posting_has_a_gap_and_proofs():
    for job in JOBS.values():
        ms = map_posting(job["text"])
        assert sum(m.fact is None for m in ms) == 1
        assert sum(m.fact is not None for m in ms) >= 5


def test_known_mappings():
    by = {m.requirement: m.fact.id if m.fact else None for m in map_posting(JOBS["founding"]["text"])}
    assert by["Run a text-message workflow that reminds candidates"] == "F9"
    assert by["Maintain a browser extension that works on third-party pages"] == "F3"
    assert by["Write production Rust for the matching core"] is None


def test_offline_draft_passes_own_checker():
    d = generate(map_posting(JOBS["llm"]["text"]), JOBS["llm"]["text"], "offline")
    assert d.kept and all(s["ok"] for s in d.kept)
    assert d.gaps == ["Maintain native iOS clients"]


def test_checker_catches_each_class():
    cases = {
        "numbers": "I cut API spend by 52%. [F4]",
        "forbid": "I published an extension to the Chrome Web Store. [F3]",
        "banned": "A world-class engineer who built the storefront with Stripe checkout. [F1]",
        "citation": "I built the storefront with Stripe checkout.",
        "support": "I trained a speech model for call translation. [F5]",
    }
    for kind, s in cases.items():
        assert kind in {f["check"] for f in check_sentence(s).flags}, kind


def test_echo_against_posting():
    posting = JOBS["founding"]["text"]
    v = check_sentence("Own reliability, credits and API costs as usage grows. [F14]", posting)
    assert any(f["check"] == "echo" for f in v.flags)


def test_faithful_sentence_passes():
    assert check_sentence("I added an LLM gateway across three providers and cut monthly API spend by 38%. [F4]").ok


def test_answer_lines_and_abstain():
    assert answer_lines("Tell us about something you built and the technical decisions you owned.")
    assert answer_lines("zzz qqq") == []


def test_llm_engine_unconfigured_falls_back(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    d = generate(map_posting(JOBS["llm"]["text"]), "", "llm")
    assert d.fell_back and d.kept and d.cost == 0


def test_llm_output_filtered_by_checker(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    from appwriter import gateway
    reply = "I cut API spend by 90% with a gateway. [F4]\nI added an LLM gateway across three providers. [F4]"
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: (reply, "fallback", "small model"))
    d = generate(map_posting(JOBS["llm"]["text"]), "", "llm")
    assert d.tier == "fallback" and len(d.dropped) == 1 and len(d.kept) == 1 and d.cost >= 1


def test_llm_all_rejected_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    from appwriter import gateway
    monkeypatch.setattr(gateway, "chat", lambda *a, **k: ("Nothing cited here.", "fallback", ""))
    d = generate(map_posting(JOBS["llm"]["text"]), "", "llm")
    assert d.fell_back and d.kept and d.dropped


def test_credits_guard(monkeypatch):
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://x")
    d = generate(map_posting(JOBS["llm"]["text"]), "", "llm", credits_left=0)
    assert d.fell_back and "credits" in d.note


def test_ledger():
    lg = Ledger()
    assert lg.balance("a") == START
    assert lg.charge("a", 4, "x") == START - 4
    assert lg.charge("a", 999, "x") == 0
    assert lg.history("a")[0]["credits"] == 4


def test_cost_and_prompt():
    ms = map_posting(JOBS["founding"]["text"])
    assert cost_credits(build_prompt(ms), "x" * 300) >= 1
    assert len(offline_lines(ms)) == len({m.fact.id for m in ms if m.fact})


def test_eval_gate_blocks_weakened_variants():
    rep = run_all()
    assert rep["variants"]["full"]["passes_gate"]
    for name in ("no_numbers", "no_forbid", "no_support", "no_echo", "loose_support"):
        assert not rep["variants"][name]["passes_gate"], name


def test_gate_logic():
    base = load_baseline()
    assert gate(base, base) == []
    assert gate({**base, "recall": base["recall"] - 0.1}, base)
    assert run({"checks": ()})["recall"] < base["recall"]


def test_check_text_splits_lines():
    assert len(check_text("One. [F1]\nTwo. [F2]")) == 2
