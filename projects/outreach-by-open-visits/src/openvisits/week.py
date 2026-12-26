"""The three things a visitor can start: send a wave, let the replies come in, read one reply. Each returns new steps for the log."""
from pydantic import BaseModel, Field

from . import agent
from .board import Board, State, Step
from .homeowners import first_reply, second_reply
from .inputs import InputError
from .reading import settle


class Send(BaseModel):
    state: State
    everyone: bool = False


class Read(BaseModel):
    state: State
    id: str = Field(max_length=80)
    text: str = Field(min_length=1, max_length=600)


def _done(board: Board, steps: list[Step], source: str = "", why: str = "") -> dict:
    return {"steps": [s.model_dump() for s in steps], "source": source, "why": why, "board": board.view()}


def send(state: State, everyone: bool) -> dict:
    board = Board(state)
    if board.pending:
        raise InputError("The last texts have no answers yet. Let the replies come in first.")
    ids = []
    for trade in board.trades():
        ranked, n = board.wave(trade)
        ids += [c["id"] for c in (ranked if everyone else ranked[:n])]
    if not ids:
        raise InputError("There is nobody to text now.")
    step = Step(kind="wave", ids=ids)
    board.apply(step)
    return _done(board, [step])


def _handle(board: Board, messages: dict[str, str]) -> tuple[list[Step], str, str]:
    if not messages:
        return [], "", ""
    found, why = agent.read(messages)
    steps = []
    for i, text in messages.items():
        step = board.answer(i, text, settle(text, found.get(i)))
        board.apply(step)
        steps.append(step)
    return steps, "model" if found else "rules", why


def replies(state: State) -> dict:
    board = Board(state)
    past = {k: yes / texts if texts else 0.1 for k, (texts, yes) in board.history.items()}
    first = {}
    for i, p in board.people.items():
        c = board.customers[i]
        if p["status"] == "texted" and not p["closed"] and (text := first_reply(i, past.get((c["trade"], c["reason"]), 0.1))):
            first[i] = text
    steps, source, why = _handle(board, first)
    for _ in range(3):  # a time can go to somebody else while a homeowner thinks
        for i in board.to_ask():
            if i in board.to_ask() and (offer := board.offer_for(i)):
                steps.append(offer)
                board.apply(offer)
        again = {i: second_reply(i, len(board.people[i]["offer"])) for i in board.to_ask()}
        more, source2, why2 = _handle(board, again)
        steps, source, why = steps + more, "rules" if "rules" in (source, source2) else source or source2, why or why2
    if board.pending:
        steps.append(Step(kind="close"))
        board.apply(steps[-1])
    if not steps:
        raise InputError("No homeowner has anything to answer.")
    return _done(board, steps, source, why)


def read(state: State, i: str, text: str) -> dict:
    board = Board(state)
    if i not in board.people:
        raise InputError("This homeowner was not texted, so there is no reply to read.")
    steps, source, why = _handle(board, {i: text})
    return _done(board, steps, source, why)
