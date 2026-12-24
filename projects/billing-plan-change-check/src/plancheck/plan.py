"""A billing plan read from XML. Every setting has one path, one unit and one allowed range."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from decimal import Decimal, InvalidOperation

MAX_XML = 20_000


class InputError(ValueError):
    """The visitor's input cannot be used. The text says where and why."""


def cents(text: str) -> int:
    value = Decimal(text)
    if value != value.quantize(Decimal("0.01")):
        raise InvalidOperation
    return int(value * 100)


# path: (kind, lowest, highest or allowed words, what it is called on the screen)
SETTINGS: dict[str, tuple] = {
    "downPayment/@percent": ("int", 0, 100, "Down payment, percent"),
    "installments/@count": ("int", 1, 11, "Number of installments"),
    "installments/@firstDueAfterDays": ("int", 1, 90, "First installment due after, days"),
    "installments/@remainder": ("word", ("first", "last"), None, "Left-over cents go on installment"),
    "invoice/@leadDays": ("int", 1, 60, "Invoice sent before due date, days"),
    "invoice/@minimum": ("money", 0, 50_000, "Smallest invoice"),
    "invoice/@installmentFee": ("money", 0, 5_000, "Installment fee"),
    "adjustment/@increase": ("word", ("nextInvoice", "spread"), None, "A premium increase goes on"),
    "adjustment/@decrease": ("word", ("nextInvoice", "spread"), None, "A premium decrease goes on"),
    "adjustment/@recalculate": ("word", ("unbilled", "all"), None, "Installments a spread may change"),
    "nonPay/@tolerance": ("money", 0, 10_000, "Short payment that is let go, up to"),
    "nonPay/@graceDays": ("int", 0, 30, "Days after due date before a cancellation notice"),
    "nonPay/@noticeDays": ("int", 1, 60, "Days from notice to cancellation"),
}

Plan = dict[str, int | str]


def _root(xml: str, which: str) -> ET.Element:
    if len(xml) > MAX_XML:
        raise InputError(f"{which}: the XML is longer than {MAX_XML:,} characters.")
    # A plan has no use for a DOCTYPE, and entities are how XML input blows up.
    if re.search(r"<!(DOCTYPE|ENTITY)", xml, re.I):
        raise InputError(f"{which}: a DOCTYPE is not accepted.")
    try:
        root = ET.fromstring(xml, parser=ET.XMLParser(target=ET.TreeBuilder(insert_comments=True)))
    except ET.ParseError as e:
        raise InputError(f"{which}: the XML cannot be read, line {e.position[0]}, column {e.position[1] + 1}.") from None
    if root.tag != "billingPlan":
        raise InputError(f"{which}: the outer element must be <billingPlan>, not <{str(root.tag)[:40]}>.")
    return root


def read_plan(xml: str, which: str) -> Plan:
    root = _root(xml, which)
    plan: Plan = {}
    known = {p.split("/@")[0] for p in SETTINGS}
    for child in root:
        if not isinstance(child.tag, str):
            continue
        if child.tag not in known:
            raise InputError(f"{which}: <{child.tag[:40]}> is not an element of a billing plan.")
        if len(root.findall(child.tag)) > 1:
            raise InputError(f"{which}: <{child.tag}> is there twice.")
        if any(isinstance(inner.tag, str) for inner in child):
            raise InputError(f"{which}: <{child.tag}> cannot hold other elements. Its settings are attributes.")
        for name in child.attrib:
            if f"{child.tag}/@{name}" not in SETTINGS:
                raise InputError(f"{which}: <{child.tag}> has no setting {name[:40]}.")
    for path, (kind, low, high, _) in SETTINGS.items():
        tag, name = path.split("/@")
        element = root.find(tag)
        text = None if element is None else element.get(name)
        if text is None:
            raise InputError(f"{which}: {tag} {name} is missing.")
        if kind == "word":
            if text not in low:
                raise InputError(f'{which}: {tag} {name} is "{text[:40]}". It must be {" or ".join(low)}.')
            plan[path] = text
            continue
        try:
            value = cents(text) if kind == "money" else int(text) if re.fullmatch(r"\d{1,6}", text) else None
        except (InvalidOperation, ValueError, OverflowError):
            value = None
        if value is None or not low <= value <= high:
            limits = f"{low / 100:.2f} to {high / 100:.2f}" if kind == "money" else f"{low} to {high}"
            raise InputError(f'{which}: {tag} {name} is "{text[:40]}". It must be a number from {limits}.')
        plan[path] = value
    return plan


def show(path: str, value: int | str) -> str:
    return f"${value / 100:,.2f}" if SETTINGS[path][0] == "money" else str(value)


def changes(current: Plan, proposed: Plan) -> list[str]:
    return [p for p in SETTINGS if current[p] != proposed[p]]


def edit(xml: str, values: dict[str, str]) -> str:
    """The same XML with these settings set. Comments and layout inside the file stay as written."""
    root = _root(xml, "New plan")
    read_plan(xml, "New plan")
    for path, value in values.items():
        if path not in SETTINGS:
            raise InputError("That is not a setting of a billing plan.")
        tag, name = path.split("/@")
        root.find(tag).set(name, value)
    out = ET.tostring(root, encoding="unicode") + "\n"
    read_plan(out, "New plan")
    return out


def raw(xml: str, path: str) -> str:
    tag, name = path.split("/@")
    return _root(xml, "Plan in use").find(tag).get(name)


def title(xml: str) -> str:
    root = _root(xml, "New plan")
    return " ".join(filter(None, (root.get("id", "")[:30], root.get("version", "")[:20]))) or "without a name"
