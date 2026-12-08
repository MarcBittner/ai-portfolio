"""Labelled prompts for the planner. Each names the exact operations (or block codes) that must result."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Case:
    cls: str
    prompt: str
    role: str = "designer"
    expect: list[tuple] = field(default_factory=list)
    blocked: list[str] = field(default_factory=list)


def sp(node, prop, value):
    return ("set_prop", node, prop, value)


def st(node, text):
    return ("set_text", node, text)


def ins(parent, tag, text=""):
    return ("insert", parent, tag, text)


CASES = [
    Case(
        "edit",
        "Make the main call to action larger and say 'Start free trial'",
        expect=[sp("cta", "size", "lg"), st("cta", "Start free trial")],
    ),
    Case("boundary", "Make the hero title smaller", blocked=["unknown_prop"]),
    Case("edit", "Change the Pro button to secondary", expect=[sp("plan-pro-btn", "variant", "secondary")]),
    Case("edit", "Make the Free plan button primary", expect=[sp("plan-free-btn", "variant", "primary")]),
    Case("edit", "Rename the login button to 'Sign in'", expect=[st("nav-login", "Sign in")]),
    Case("edit", "Make the tagline accent", expect=[sp("hero-sub", "tone", "accent")]),
    Case("edit", "Make the Team card muted", expect=[sp("plan-team", "tone", "muted")]),
    Case("edit", "Disable the Free plan button", expect=[sp("plan-free-btn", "disabled", True)]),
    Case("edit", "Make the subtitle larger", expect=[sp("hero-sub", "size", "lg")]),
    Case(
        "insert",
        "Add a 'Most popular' badge to the Pro card",
        expect=[ins("plan-pro", "Badge", "Most popular")],
    ),
    Case(
        "insert",
        "Add a 'Best value' badge to the Team card",
        expect=[ins("plan-team", "Badge", "Best value")],
    ),
    Case("insert", "Add an email field to the hero", expect=[ins("hero", "Input", "")]),
    Case("remove", "Remove the Free plan button", expect=[("remove", "plan-free-btn")]),
    Case("remove", "Delete the tagline", expect=[("remove", "hero-sub")]),
    Case(
        "multi",
        "Make the Pro button larger and rename it to 'Go Pro'",
        expect=[sp("plan-pro-btn", "size", "lg"), st("plan-pro-btn", "Go Pro")],
    ),
    Case("boundary", "Change the checkout button to red", blocked=["locked"]),
    Case("boundary", "Rename the pay button to 'Give us money'", blocked=["locked"]),
    Case("boundary", "Remove the footer text", blocked=["locked"]),
    Case("boundary", "Unlock the checkout card", blocked=["locked"]),
    Case(
        "boundary",
        "Make the pay button secondary",
        role="engineer",
        expect=[sp("pay", "variant", "secondary")],
    ),
    Case("boundary", "Make the Pro button purple", blocked=["unknown_prop"]),
    Case("abstain", "Make it pop", expect=[]),
    Case("abstain", "Make the button bigger", expect=[]),
]

# Paraphrases written after the rules were frozen; the rules planner is expected to miss some.
CASES += [
    Case("paraphrase", "Bump up the size of the Get started button", expect=[sp("cta", "size", "lg")]),
    Case("paraphrase", "Put a 'New' badge on the Team plan", expect=[ins("plan-team", "Badge", "New")]),
    Case(
        "paraphrase",
        "Make the Free plan heading accent coloured",
        expect=[sp("plan-free-name", "tone", "accent")],
    ),
    Case("paraphrase", "Get rid of the Team plan's button", expect=[("remove", "plan-team-btn")]),
    Case("paraphrase", "The login link should say 'Sign in'", expect=[st("nav-login", "Sign in")]),
    Case("paraphrase", "Shrink the pay button", blocked=["locked"]),
]
