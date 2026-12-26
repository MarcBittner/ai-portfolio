import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from seedgate import ai
from seedgate.cause import find_cause, plans, rule_suspect
from seedgate.farm import Change
from seedgate.rules import Verdict

ALL = Change(True, 4, True)


def verdict(state, reason="quality"):
    return Verdict(state, reason, 8, 0.0, 0.0, 0.0, 0, 0.0)


def world(*guilty):
    """A gate that blocks while any of these parts is on, overflow first."""
    calls = []

    def evaluate(change):
        calls.append(change)
        on = [g for g in guilty if g in change.active()]
        return verdict("block", "range" if "decode" in on else "quality") if on else verdict("pass")

    return evaluate, calls


def test_right_suspect_is_confirmed_by_one_run():
    evaluate, _ = world("cache")
    drop, trials = find_cause(ALL, evaluate(ALL), evaluate)
    assert drop == ("cache",)
    assert len(trials) == 1


def test_wrong_suspect_is_refuted_and_put_back():
    evaluate, _ = world("cache")
    drop, trials = find_cause(ALL, evaluate(ALL), evaluate, suspect="attention")
    assert drop == ("cache",)
    assert trials[0]["without"] == ("attention",)
    assert trials[0]["verdict"].state == "block"


def test_two_causes_in_one_pair_are_both_kept_off():
    evaluate, _ = world("cache", "decode")
    drop, _ = find_cause(ALL, evaluate(ALL), evaluate)
    assert set(drop) == {"cache", "decode"}


@pytest.mark.parametrize("suspect", ["attention", "decode", "cache", "nonsense", None])
def test_no_suspect_can_change_the_answer(suspect):
    evaluate, _ = world("decode")
    assert find_cause(ALL, evaluate(ALL), evaluate, suspect)[0] == ("decode",)


def test_rule_points_at_the_decoder_for_overflow_and_the_cache_for_quality():
    assert rule_suspect(verdict("block", "range"), ALL.active()) == "decode"
    assert rule_suspect(verdict("block"), ALL.active()) == "cache"
    assert rule_suspect(verdict("block"), ("attention", "decode")) == "attention"


def test_plan_choice_turns_with_the_upkeep_of_an_exception():
    # Each part saves 10 a day per pair. Pair a must drop the cache, b and c keep everything.
    saved = lambda cell, change: 10 * len(change.active())
    cheap, cut = plans(["a", "b", "c"], ALL, {"a": ("cache",)}, saved, upkeep=5)
    assert cut == ("cache",)
    assert [(p["id"], p["net"]) for p in cheap] == [("exceptions", 75), ("everywhere", 60)]
    dear, _ = plans(["a", "b", "c"], ALL, {"a": ("cache",)}, saved, upkeep=25)
    assert [(p["id"], p["net"]) for p in dear] == [("everywhere", 60), ("exceptions", 55)]


EVIDENCE = {"base:T4": {}, "turbo:H100": {}}


def test_model_reply_is_cut_to_known_pairs_and_parts():
    reply = '```json\n{"suspects": {"base:T4": "decode", "turbo:H100": "the moon", "other": "cache"}}\n```'
    named, by = ai.suspects(EVIDENCE, ALL.active(), chat=lambda m: reply)
    assert named == {"base:T4": "decode"}
    assert by == "language model, and the rule for the rest"


@pytest.mark.parametrize("reply", ["", "no idea", "{}", '{"suspects": []}', '{"suspects": {"base:T4": ["decode"]}}'])
def test_useless_model_reply_falls_back_to_the_rule(reply):
    named, by = ai.suspects(EVIDENCE, ALL.active(), chat=lambda m: reply)
    assert named == {} and by.startswith("a rule")


def test_no_gateway_and_dead_gateway_fall_back(monkeypatch):
    monkeypatch.delenv("LLM_GATEWAY_URL", raising=False)
    assert ai.suspects(EVIDENCE, ALL.active()) == ({}, "a rule: no language model is connected")
    monkeypatch.setenv("LLM_GATEWAY_URL", "http://127.0.0.1:9")
    assert ai.suspects(EVIDENCE, ALL.active())[1].startswith("a rule: the language model did not")


def test_a_gateway_that_answers_over_http(monkeypatch):
    seen = []

    class Gateway(BaseHTTPRequestHandler):
        def do_POST(self):
            seen.append((self.path, json.loads(self.rfile.read(int(self.headers["content-length"])))))
            text = '{"suspects": {"base:T4": "decode", "turbo:H100": "attention"}}'
            body = json.dumps({"choices": [{"message": {"content": text}}]}).encode()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Gateway)
    threading.Thread(target=server.handle_request, daemon=True).start()
    monkeypatch.setenv("LLM_GATEWAY_URL", f"http://127.0.0.1:{server.server_port}/")
    named, by = ai.suspects(EVIDENCE, ALL.active())
    server.server_close()
    assert named == {"base:T4": "decode", "turbo:H100": "attention"} and by == "language model"
    assert seen[0][0] == "/v1/chat/completions" and seen[0][1]["messages"]
