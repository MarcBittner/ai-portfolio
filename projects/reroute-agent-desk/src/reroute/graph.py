"""A small state graph in the LangGraph shape: named nodes, conditional edges, an interrupt before chosen nodes.

The nodes are plain functions from state to a partial state, so they also compile under LangGraph
(tests/test_langgraph.py runs both and compares).
"""
from collections.abc import Callable

END = "__end__"


class Graph:
    def __init__(self) -> None:
        self.nodes: dict[str, Callable[[dict], dict]] = {}
        self.edges: dict[str, Callable[[dict], str]] = {}
        self.entry = ""

    def node(self, name: str, fn: Callable[[dict], dict], then: str | Callable[[dict], str]) -> None:
        self.entry = self.entry or name
        self.nodes[name] = fn
        self.edges[name] = then if callable(then) else (lambda _s, t=then: t)

    def run(self, state: dict, start: str = "", pause_before: tuple[str, ...] = (), max_steps: int = 24) -> dict:
        at = start or self.entry
        resumed = bool(start)
        while at != END:
            if at in pause_before and not resumed:
                return {**state, "next": at}
            resumed = False
            if state["steps"] >= max_steps:
                return {**state, "next": END, "outcome": "stopped", "answer": "Step budget used up. Handed to a person."}
            state = {**state, **self.nodes[at](state), "steps": state["steps"] + 1}
            at = self.edges[at](state)
        return {**state, "next": END}
