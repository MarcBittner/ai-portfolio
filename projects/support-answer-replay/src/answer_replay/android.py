"""Reads one screen from `adb shell uiautomator dump` and looks for the controls that an answer names.

One screen has no routes and no effects, so this checks labels only.
"""
import re
from xml.etree.ElementTree import Element, ParseError, XMLPullParser

from pydantic import BaseModel

from .models import Answer, same_words

SCOPE = "labels only: the result was not checked"


class Seen(BaseModel):
    label: str
    kind: str
    tappable: bool
    enabled: bool


class StepOnScreen(BaseModel):
    step: int
    control: str
    status: str
    note: str


class ScreenCheck(BaseModel):
    scope: str = SCOPE
    package: str
    controls: list[Seen]
    steps: list[StepOnScreen]
    could_not_read: list[str]


class BadDump(ValueError):
    pass


def elements(xml: str) -> tuple[list[tuple[Element, list[Element]]], list[str]]:
    """Every node with its parents, as far as the text can be read, and what stopped the reading."""
    begin = xml.find("<hierarchy")
    if begin < 0:
        raise BadDump("This is not a uiautomator dump: there is no <hierarchy> element.")
    # Entities have no place in a dump and can be used to exhaust memory.
    if re.search(r"<!(DOCTYPE|ENTITY)", xml, re.IGNORECASE):
        raise BadDump("This file declares a document type. A uiautomator dump never does.")
    closing = xml.rfind("</hierarchy>")
    body = xml[begin:closing + len("</hierarchy>")] if closing > 0 else xml[begin:]
    parser, problems, nodes, stack = XMLPullParser(["start", "end"]), [], [], []
    try:
        parser.feed(body)
    except ParseError as e:
        problems.append(f"The XML breaks at line {e.position[0]}, column {e.position[1]}. Everything after it is missing.")
    try:
        for event, node in parser.read_events():
            if event == "start":
                if node.tag == "node":
                    nodes.append((node, list(stack)))
                stack.append(node)
            else:
                stack.pop()
    except ParseError as e:
        problems.append(f"The XML breaks at line {e.position[0]}, column {e.position[1]}. Everything after it is missing.")
    if stack and not problems:
        problems.append(f"The file ends too early: {len(stack)} elements are not closed. Everything after it is missing.")
    return nodes, problems


def own_label(n: Element) -> str:
    return (n.get("text") or n.get("content-desc") or "").strip()


def read_screen(xml: str) -> tuple[str, list[Seen], list[str]]:
    nodes, problems = elements(xml)
    if not nodes:
        raise BadDump("The dump holds no screen elements." + (f" {problems[0]}" if problems else ""))
    seen: list[Seen] = []
    silent = 0
    web = False
    named: set[int] = set()
    for n, parents in nodes:
        kind = n.get("class", "").rsplit(".", 1)[-1] or "View"
        web |= kind == "WebView"
        label = own_label(n)
        if not label or id(n) in named:
            continue
        # A row in a settings list is tappable as a whole; its words sit in a child that is not.
        holder = n if tappable(n) else next((p for p in reversed(parents) if tappable(p)), None)
        if holder is not None:
            named.add(id(holder))
        seen.append(Seen(label=label, kind=kind, tappable=holder is not None,
                         enabled=(holder if holder is not None else n).get("enabled") != "false"))
    for n, parents in nodes:
        # The switch inside a named row is not a second, nameless control.
        if any(id(p) in named for p in parents):
            continue
        if tappable(n) and id(n) not in named and not own_label(n) and not any(own_label(x) for x in n.iter("node")):
            silent += 1
    if silent:
        problems.append(f"{silent} tappable element{'s have' if silent > 1 else ' has'} no words, such as an icon "
                        "without a description.")
    if web:
        problems.append("Part of this screen is a web page. Its controls may be missing from the dump.")
    return nodes[0][0].get("package", ""), seen, problems


def tappable(n: Element) -> bool:
    return n.get("clickable") == "true" or n.get("checkable") == "true"


def check_screen(xml: str, a: Answer) -> ScreenCheck:
    package, seen, problems = read_screen(xml)
    steps = []
    for s in a.steps:
        if not s.control:
            continue
        hits = [x for x in seen if same_words(x.label) == same_words(s.control)]
        live = [x for x in hits if x.tappable and x.enabled]
        if len(live) == 1:
            status, note = "on this screen", "The name matches one control that can be tapped."
        elif live:
            status, note = "unclear", f"{len(live)} controls on this screen have this name."
        elif any(x.tappable for x in hits):
            status, note = "switched off", "The control is there but it is disabled."
        elif hits:
            status, note = "text only", "The words are on the screen, but not on something that can be tapped."
        else:
            status, note = "not on this screen", "No element has this name. It may be on another screen."
        steps.append(StepOnScreen(step=s.number, control=s.control, status=status, note=note))
    return ScreenCheck(package=package, controls=seen, steps=steps, could_not_read=problems)
