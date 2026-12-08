"""The design system the agent may touch: components, allowed props and values, allowed nesting."""

from __future__ import annotations

from dataclasses import dataclass, field

SIZES = ["sm", "md", "lg"]
TONES = ["default", "muted", "accent"]


@dataclass(frozen=True)
class Component:
    props: dict[str, object] = field(default_factory=dict)
    children: tuple[str, ...] = ()
    text: bool = False


# A prop spec is a list (enum), "bool", ("str", max_len) or ("int", lo, hi).
COMMON = {"id": ("str", 32), "owner": ["engineering", "design"]}
PROTECTED = {"id", "owner"}

COMPONENTS: dict[str, Component] = {
    "Page": Component(children=("Navbar", "Hero", "Row", "Card", "Footer")),
    "Navbar": Component({"brand": ("str", 24)}, children=("Button", "Text")),
    "Hero": Component(children=("Heading", "Text", "Button", "Input", "Badge")),
    "Row": Component({"gap": ("int", 1, 8)}, children=("Card", "Button")),
    "Card": Component(
        {"tone": ["default", "accent", "muted"], "elevated": "bool"},
        children=("Heading", "Text", "Button", "Badge", "Input"),
    ),
    "Heading": Component({"level": ("int", 1, 3), "tone": TONES}, text=True),
    "Text": Component({"tone": TONES, "size": SIZES}, text=True),
    "Button": Component(
        {"variant": ["primary", "secondary", "ghost"], "size": SIZES, "disabled": "bool"}, text=True
    ),
    "Badge": Component({"tone": ["info", "success", "warn"]}, text=True),
    "Input": Component({"placeholder": ("str", 40), "type": ["text", "email"]}),
    "Footer": Component(children=("Text",)),
}

FORBIDDEN_CHARS = set('"<>{}\n\\')
MAX_NODES = 120
MAX_TEXT = 80


def check_value(spec: object, value: object) -> str | None:
    """Return None when the value fits the spec, else a short reason."""
    if isinstance(spec, list):
        return None if value in spec else f"must be one of {', '.join(map(str, spec))}"
    if spec == "bool":
        return None if isinstance(value, bool) else "must be true or false"
    assert isinstance(spec, tuple)
    if spec[0] == "str":
        if not isinstance(value, str) or isinstance(value, bool):
            return "must be text"
        if len(value) > spec[1]:
            return f"longer than {spec[1]} characters"
        if FORBIDDEN_CHARS & set(value):
            return "contains markup characters"
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        return "must be a whole number"
    return None if spec[1] <= value <= spec[2] else f"must be between {spec[1]} and {spec[2]}"


def prop_spec(tag: str, prop: str) -> object | None:
    comp = COMPONENTS.get(tag)
    if comp is None:
        return None
    return comp.props.get(prop, COMMON.get(prop))


def summary() -> dict[str, dict[str, object]]:
    return {
        tag: {"props": {**c.props, **COMMON}, "children": list(c.children), "text": c.text}
        for tag, c in COMPONENTS.items()
    }
