"""The part of SCXML this program runs: nested <state>, <final>, initial, <transition event target>
and <onentry><send event>. Event names match exactly; a child's transition wins over its parent's.
No conditions, data model, history or parallel states: a file that uses them is refused.
"""

from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree

NS = "{http://www.w3.org/2005/07/scxml}"


@dataclass(frozen=True)
class State:
    id: str
    parent: str
    initial: str
    final: bool
    on: dict
    sends: tuple


@dataclass(frozen=True)
class Chart:
    source: str
    initial: str
    states: dict

    def leaf(self, state):
        while self.states[state].initial:
            state = self.states[state].initial
        return state

    def target(self, state, event):
        while state:
            if event in self.states[state].on:
                return self.states[state].on[event]
            state = self.states[state].parent
        return None

    def leaves(self):
        return [s.id for s in self.states.values() if not s.initial]

    def edges(self):
        """Every (state, event, target) a leaf state can take, inherited ones included."""
        for state in self.leaves():
            if self.states[state].final:
                continue
            seen, node = set(), state
            while node:
                for event, target in self.states[node].on.items():
                    if event not in seen:
                        seen.add(event)
                        yield state, event, self.leaf(target)
                node = self.states[node].parent


def parse(source):
    root = ElementTree.fromstring(source.encode())
    states = {}

    def walk(element, parent):
        for child in element:
            tag = child.tag.removeprefix(NS)
            if tag not in ("state", "final"):
                continue
            on, sends = {}, []
            for inner in child:
                kind = inner.tag.removeprefix(NS)
                if kind == "transition":
                    if set(inner.attrib) != {"event", "target"}:
                        raise ValueError(f"unsupported transition in {child.get('id')}")
                    on[inner.get("event")] = inner.get("target")
                elif kind == "onentry":
                    sends += [send.get("event") for send in inner if send.tag == f"{NS}send"]
                    if len(sends) != len(inner):
                        raise ValueError("only <send> is supported in <onentry>")
                elif kind not in ("state", "final"):
                    raise ValueError(f"unsupported element <{kind}>")
            states[child.get("id")] = State(child.get("id"), parent, child.get("initial", ""), tag == "final",
                                            on, tuple(sends))
            walk(child, child.get("id"))

    walk(root, "")
    for state in states.values():
        for target in state.on.values():
            if target not in states:
                raise ValueError(f"no state {target}")
    return Chart(source, root.get("initial"), states)


CHART = parse((Path(__file__).parent / "data" / "call_agent.scxml").read_text())


class Machine:
    def __init__(self, chart=CHART):
        self.chart = chart
        self.state = chart.leaf(chart.initial)

    def fire(self, event):
        """Take the transition for `event` if the file has one from here. Returns whether the state changed."""
        target = self.chart.target(self.state, event)
        if target is None or self.chart.leaf(target) == self.state:
            return False
        self.state = self.chart.leaf(target)
        return True

    @property
    def sends(self):
        return self.chart.states[self.state].sends

    @property
    def done(self):
        return self.chart.states[self.state].final
