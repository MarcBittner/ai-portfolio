"""The same nodes and routing under LangGraph give the same run as the small runner the demo ships."""
from typing import Any

import pytest

from reroute import agent

langgraph = pytest.importorskip("langgraph.graph")
State = dict[str, Any]


def compile_langgraph():
    from typing import TypedDict

    mine = agent.build()
    keys = ("question switches trace cost steps next kind entities answer outcome rows evidence hits query graded "
            "quarantined steered rejected plans proposal verdict decision approved order").split()
    schema = TypedDict("S", {k: Any for k in keys}, total=False)
    g = langgraph.StateGraph(schema)
    for name, fn in mine.nodes.items():
        g.add_node(f"do_{name}", lambda s, fn=fn: {**fn(s), "steps": s["steps"] + 1})
    g.add_edge(langgraph.START, f"do_{mine.entry}")
    for name, route in mine.edges.items():
        g.add_conditional_edges(f"do_{name}", lambda s, r=route: langgraph.END if r(s) == "__end__" else f"do_{r(s)}")
    return g.compile()


@pytest.mark.parametrize("question", [
    "Reroute SH-104, Brisco is closed", "Reroute SH-107, Brisco is closed", "How long is the storage grace at Dunmore?",
    "Which consignees are affected if Brisco closes?"])
def test_same_run_under_langgraph(question):
    theirs = compile_langgraph().invoke({**agent.start(question, {"approval": False}), "decision": "approve"})
    mine = agent.GRAPH.run({**agent.start(question, {"approval": False}), "decision": "approve"})
    assert [t["node"] for t in theirs["trace"]] == [t["node"] for t in mine["trace"]]
    assert theirs["answer"] == mine["answer"] and theirs.get("order") == mine.get("order")
