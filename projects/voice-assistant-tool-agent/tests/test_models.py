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
