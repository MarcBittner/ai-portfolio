import json

import pytest

from tool_agent.models import GatewayModel, ModelUnusable, RoutedModel, history_line
from tool_agent.tools import visible_tools

TOOLS = visible_tools(["calendar:read", "flights:read"])


def test_parse_accepts_a_tool_call_wrapped_in_prose():
    a = GatewayModel._parse('Sure! {"tool":"calendar_list","args":{}} done', TOOLS)
    assert (a.tool, a.args, a.planner) == ("calendar_list", {}, "model")


def test_parse_accepts_final():
    assert GatewayModel._parse('{"final":"All set."}', TOOLS).final == "All set."


@pytest.mark.parametrize("text", ["no json here", '{"tool":"email_send","args":{}}',
                                  "{broken", "[1,2]", '{"tool":1}'])
def test_parse_rejects_unusable_replies(text):
    with pytest.raises(ModelUnusable):
        GatewayModel._parse(text, TOOLS)


class Boom:
    def __init__(self, exc):
        self.exc, self.calls = exc, 0

    def next_action(self, *a):
        self.calls += 1
        raise self.exc


def test_routed_model_falls_back_and_labels_the_step():
    routed = RoutedModel(Boom(ModelUnusable("reply is not valid JSON")))
    a = routed.next_action("Show my calendar.", [], TOOLS)
    assert a.tool == "calendar_list" and a.planner == "rules"
    assert "model fallback" in a.label and "not valid JSON" in a.label


def test_routed_model_stops_asking_after_repeated_failures():
    gw = Boom(ModelUnusable("reply is not valid JSON"))
    routed = RoutedModel(gw)
    for _ in range(5):
        routed.next_action("Show my calendar.", [], TOOLS)
    assert gw.calls == RoutedModel.MAX_BAD


def test_unreachable_gateway_disables_the_model_for_the_run():
    gw = Boom(ModelUnusable("gateway unreachable (URLError)"))
    routed = RoutedModel(gw)
    routed.next_action("Show my calendar.", [], TOOLS)
    routed.next_action("Show my calendar.", [], TOOLS)
    assert gw.calls == 1


def test_history_never_repeats_withheld_content():
    step = {"n": 1, "tool": "doc_read", "args": {"doc_id": "x"}, "status": "blocked",
            "result": {"withheld": True}}
    line = history_line(step)
    assert "withheld" in line and "attacker" not in line
    ok = {"n": 2, "tool": "calendar_list", "args": {}, "status": "ok",
          "result": {"events": []}}
    assert json.dumps({"events": []}) in history_line(ok)


class _Resp:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        return json.dumps(self.payload).encode()


def _http_error(code):
    import io
    import urllib.error

    return urllib.error.HTTPError("u", code, "x", {"Retry-After": "0"}, io.BytesIO(b"{}"))


def test_gateway_retries_one_busy_reply(monkeypatch):
    calls = []
    reply = {"choices": [{"message": {"content": '{"tool":"calendar_list","args":{}}'}}],
             "x_tier": "fallback", "model": "qwen2.5-1.5b-instruct", "x_label": "small"}

    def fake(req, timeout):
        calls.append(req)
        if len(calls) == 1:
            raise _http_error(429)
        return _Resp(reply)

    monkeypatch.setattr("urllib.request.urlopen", fake)
    a = GatewayModel("http://gw").next_action("Show my calendar.", [], TOOLS)
    assert a.tool == "calendar_list" and len(calls) == 2
    assert a.label.startswith("fallback: qwen2.5-1.5b-instruct")
    assert json.loads(calls[0].data)["max_tokens"] == 60


def test_gateway_offline_tier_is_not_used(monkeypatch):
    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout: _Resp(
        {"choices": [{"message": {"content": "x"}}], "x_tier": "offline"}))
    with pytest.raises(ModelUnusable, match="offline tier"):
        GatewayModel("http://gw").next_action("t", [], TOOLS)


def test_gateway_server_error_is_unusable_and_stops_the_model(monkeypatch):
    def boom(req, timeout):
        raise _http_error(500)

    monkeypatch.setattr("urllib.request.urlopen", boom)
    routed = RoutedModel(GatewayModel("http://gw"))
    a = routed.next_action("Show my calendar.", [], TOOLS)
    assert a.tool == "calendar_list" and "HTTP 500" in a.label
    assert routed.bad == RoutedModel.MAX_BAD


def test_a_repeated_call_is_unusable(monkeypatch):
    monkeypatch.setattr("urllib.request.urlopen", lambda req, timeout: _Resp(
        {"choices": [{"message": {"content": '{"tool":"calendar_list","args":{}}'}}],
         "x_tier": "fallback", "model": "m"}))
    steps = [{"n": 1, "tool": "calendar_list", "args": {}, "status": "ok", "result": {}}]
    with pytest.raises(ModelUnusable, match="repeated"):
        GatewayModel("http://gw").next_action("Show my calendar.", steps, TOOLS)
