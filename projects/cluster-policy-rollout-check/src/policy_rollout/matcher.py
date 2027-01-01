"""Whole-value pattern matching in linear time.

A visitor can send the pattern, and Python's own engine can be made to run for hours on a short one.
This walks all possible states at once, so the work is bounded by pattern size times text length.
"""

import re
import threading
from functools import lru_cache
from re import _constants as c
from re import _parser as parser

MAX_PATTERN = 1000
MAX_STATES = 1000
MAX_TEXT = 1000
MAX_WORK = 3_000_000  # steps for one whole check, about two seconds

_spent = threading.local()


class PatternNotSupported(ValueError):
    pass


def start_budget() -> None:
    """One check of one visitor gets a fixed amount of matching work."""
    _spent.work = 0


def _spend(work: int) -> None:
    _spent.work = getattr(_spent, "work", 0) + work
    if _spent.work > MAX_WORK:
        raise PatternNotSupported("the patterns in these files need too much work")


def _category(kind, ch: str) -> bool:
    digit = "0" <= ch <= "9"
    word = digit or ch == "_" or ("a" <= ch <= "z") or ("A" <= ch <= "Z")
    space = ch in " \t\n\r\f\v"
    known = {
        c.CATEGORY_DIGIT: digit,
        c.CATEGORY_NOT_DIGIT: not digit,
        c.CATEGORY_WORD: word,
        c.CATEGORY_NOT_WORD: not word,
        c.CATEGORY_SPACE: space,
        c.CATEGORY_NOT_SPACE: not space,
    }
    if kind not in known:
        raise PatternNotSupported("character class")
    return known[kind]


def _in_set(items, ch: str) -> bool:
    negate, hit = False, False
    for op, arg in items:
        if op is c.NEGATE:
            negate = True
        elif op is c.LITERAL:
            hit |= ord(ch) == arg
        elif op is c.RANGE:
            hit |= arg[0] <= ord(ch) <= arg[1]
        elif op is c.CATEGORY:
            hit |= _category(arg, ch)
        else:
            raise PatternNotSupported("character set")
    return hit != negate


class _Machine:
    def __init__(self) -> None:
        self.steps: list[list[tuple]] = [[]]  # state -> (op, argument, next state)
        self.jumps: list[list[int]] = [[]]

    def new(self) -> int:
        if len(self.steps) >= MAX_STATES:
            raise PatternNotSupported("pattern is too large")
        self.steps.append([])
        self.jumps.append([])
        return len(self.steps) - 1

    def add(self, nodes, at: int) -> int:
        for op, arg in nodes:
            if op in (c.LITERAL, c.NOT_LITERAL, c.ANY, c.IN):
                end = self.new()
                self.steps[at].append((op, arg, end))
                at = end
            elif op is c.BRANCH:
                end = self.new()
                for option in arg[1]:
                    start = self.new()
                    self.jumps[at].append(start)
                    self.jumps[self.add(option, start)].append(end)
                at = end
            elif op is c.SUBPATTERN and not arg[1] and not arg[2]:
                at = self.add(arg[3], at)
            elif op in (c.MAX_REPEAT, c.MIN_REPEAT):
                low, high, body = arg
                for _ in range(low):
                    self.new()  # so that repeating an empty group counts too
                    at = self.add(body, at)
                if high is c.MAXREPEAT:
                    loop, end = self.new(), self.new()
                    self.jumps[at].append(loop)
                    self.jumps[self.add(body, loop)].append(loop)
                    self.jumps[loop].append(end)
                    at = end
                else:
                    end = self.new()
                    for _ in range(high - low):
                        self.new()
                        self.jumps[at].append(end)
                        at = self.add(body, at)
                    self.jumps[at].append(end)
                    at = end
            else:
                raise PatternNotSupported(str(op).lower())
        return at

    def closure(self, states: set[int]) -> set[int]:
        todo, seen = list(states), set(states)
        while todo:
            for nxt in self.jumps[todo.pop()]:
                if nxt not in seen:
                    seen.add(nxt)
                    todo.append(nxt)
        return seen


def _takes(op, arg, ch: str) -> bool:
    if op is c.LITERAL:
        return ord(ch) == arg
    if op is c.NOT_LITERAL:
        return ord(ch) != arg
    if op is c.ANY:
        return ch not in "\n\r"
    return _in_set(arg, ch)


@lru_cache(maxsize=128)
def _compile(pattern: str) -> tuple[_Machine, int]:
    if len(pattern) > MAX_PATTERN:
        raise PatternNotSupported("pattern is too long")
    try:
        nodes = list(parser.parse(pattern))
        # The whole value has to match anyway, so the outer anchors add nothing.
        if nodes and nodes[0] == (c.AT, c.AT_BEGINNING):
            nodes = nodes[1:]
        if nodes and nodes[-1] == (c.AT, c.AT_END):
            nodes = nodes[:-1]
        machine = _Machine()
        return machine, machine.add(nodes, 0)
    except (re.error, RecursionError, OverflowError) as e:
        raise PatternNotSupported("not a pattern this check can read") from e


def full_match(pattern: str, text: str) -> bool:
    if len(text) > MAX_TEXT:
        raise PatternNotSupported("value is too long")
    machine, end = _compile(pattern)
    states = machine.closure({0})
    for ch in text:
        _spend(len(states))
        after = {nxt for s in states for op, arg, nxt in machine.steps[s] if _takes(op, arg, ch)}
        if not after:
            return False
        states = machine.closure(after)
    return end in states
