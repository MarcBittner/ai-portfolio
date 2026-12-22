"""Ask the expert: propose a condition, replay it on later cases, then stop until a person decides."""
from typing import TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from . import gate, llm


class State(TypedDict, total=False):
    dataset: str
    type: str
    answer: str
    prompt: str
    visitor: str
    proposal: dict
    source: dict
    replay: dict
    decision: str


def with_condition(rule: dict, effect: str, condition: str = "expert=yes") -> dict:
    """The current rule with the new condition added. Approve is still the only outcome."""
    extra = {"condition": condition, "holds": effect != "exclude"}
    if effect == "also_allow":
        return {"paths": [*rule["paths"], {"when": [extra]}]}
    return {"paths": [{"when": [*p["when"], extra]} for p in rule["paths"]]}


def phrase_viewer(have, phrases: list[str]):
    needles = [p.lower().strip() for p in phrases if len(p.strip()) >= 3]

    def view(case):
        true = have(case)
        if true is None:
            return None
        text = case["facts"].lower()
        return true | ({"expert=yes"} if any(n in text for n in needles) else set())

    return view


def replay(test: list[dict], have, rule: dict, proposal: dict, target: float, strict: float, train_rate, labelled: dict | None = None) -> dict:
    """A question that every case is already labelled with is replayed on the labels; only a new one falls back to phrases."""
    question = (labelled or {}).get(proposal.get("key") or "")
    if question:
        condition, view = f"{proposal['key']}={proposal.get('answer') or 'yes'}", have
    else:
        condition, view = "expert=yes", phrase_viewer(have, proposal["phrases"])
    before = gate.judge(rule, test, have, target, strict, train_rate, offer_every=False)
    after = gate.judge(with_condition(rule, proposal["effect"], condition), test, view, target, strict, train_rate, offer_every=False)
    old_ids, new_ids = set(before["covered_ids"]), set(after["covered_ids"])
    by_id = {c["id"]: c for c in test}
    flips = [{"id": i, "from": "approved alone" if i in old_ids else "to a person", "to": "approved alone" if i in new_ids else "to a person",
              "expert_approved": by_id[i]["approve"], "facts": by_id[i]["facts"][:400]} for i in sorted(old_ids ^ new_ids)]
    lost, gained = old_ids - new_ids, new_ids - old_ids
    keys = ("covered", "right", "precision", "floor", "verdict", "why")
    return {"before": {k: before[k] for k in keys}, "after": {k: after[k] for k in keys}, "flips": flips[:40], "flip_count": len(flips),
            "lost_right": sum(by_id[i]["approve"] for i in lost), "avoided_wrong": sum(not by_id[i]["approve"] for i in lost),
            "gained_right": sum(by_id[i]["approve"] for i in gained), "gained_wrong": sum(not by_id[i]["approve"] for i in gained),
            "halves_coverage": after["covered"] * 2 < before["covered"], "matched_by": "labels" if question else "phrases",
            "label_question": question, "label_answer": proposal.get("answer") or "yes", "needs_fresh_cases": True}


class Loop:
    def __init__(self, context, budget: llm.Budget, stored: dict):
        """context(dataset, type) -> (test cases, viewer, rule, target, strict, train_rate, labelled questions)."""
        self.context, self.budget, self.stored = context, budget, stored
        g = StateGraph(State)
        g.add_node("propose", self._propose)
        g.add_node("replay", self._replay)
        g.add_node("review", self._review)
        g.add_edge(START, "propose")
        g.add_edge("propose", "replay")
        g.add_edge("replay", "review")
        g.add_edge("review", END)
        self.saver = InMemorySaver()
        self.graph = g.compile(checkpointer=self.saver)

    def _propose(self, state: State):
        try:
            self.budget.take(state["visitor"])
            proposal, meta = llm.propose(state["prompt"])
            return {"proposal": proposal.model_dump(), "source": {"live": True, **meta}}
        except llm.Unavailable as ex:
            if isinstance(ex, llm.Unreachable):
                self.budget.give_back(state["visitor"])
            kept = self.stored.get(f"{state['dataset']}|{state['type']}")
            if not kept:
                raise
            return {"proposal": kept["proposal"], "source": {"live": False, "reason": str(ex), "date": kept["date"], "model": kept["model"],
                                                            "expert_answer": kept["answer"]}}

    def _replay(self, state: State):
        test, have, rule, target, strict, train_rate, labelled = self.context(state["dataset"], state["type"])
        return {"replay": replay(test, have, rule, state["proposal"], target, strict, train_rate, labelled)}

    def _review(self, state: State):
        return {"decision": interrupt({"proposal": state["proposal"]})}

    def start(self, thread: str, state: State) -> dict:
        return self.graph.invoke(state, {"configurable": {"thread_id": thread}})

    def waiting(self, thread: str) -> bool:
        return "review" in self.graph.get_state({"configurable": {"thread_id": thread}}).next

    def decide(self, thread: str, accept: bool) -> dict:
        return self.graph.invoke(Command(resume="accept" if accept else "reject"), {"configurable": {"thread_id": thread}})

    def forget(self, thread: str) -> None:
        self.saver.delete_thread(thread)
