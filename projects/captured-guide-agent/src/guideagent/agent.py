"""Follow a captured guide inside the app. The model may suggest a control; code decides whether to touch it."""

from __future__ import annotations

import re

from . import llm
from .guides import Guide, fill
from .product import App, Element

DANGER = {"remove", "delete", "cancel", "void", "disable", "revoke", "deactivate"}
MODES = ("assistant", "replay")


def words(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9-]+", text.lower()))


def rank(label: str, means: set[str], options: list[Element]) -> list[tuple[int, Element]]:
    want = words(label) | means
    return sorted(((len(want & words(e.label)), e) for e in options), key=lambda p: -p[0])


def allowed(el: Element, role: str, means: set[str], month: str = "") -> str:
    """Why a suggested control must not be used, or '' when it may."""
    if el.role != role:
        return f"it is a {el.role}, the guide used a {role}"
    if el.destructive or words(el.label) & DANGER:
        return "it removes or undoes something and the captured step did not"
    if not words(el.label) & means:
        return "nothing in its label matches what the step is for"
    if month and month not in words(el.label):
        return f"it is not the {month} one"
    return ""


def model_pick(step_label: str, options: list[Element], visitor: str) -> tuple[Element | None, str]:
    listing = "\n".join(f"{i}. {e.role}: {e.label}" for i, e in enumerate(options, 1))
    ans = llm.chat(
        "You match a step from a how-to guide to a control on the current screen. Reply with the number only, or 0 if none does the same thing.",
        f"The guide said to use: {step_label}\nControls on screen:\n{listing}",
        visitor=visitor,
        max_tokens=5,
        timeout=12,
    )
    found = re.search(r"\d+", ans.text)
    n = int(found.group(0)) if found else 0
    tier = f"{ans.tier}: {ans.label}"
    return (options[n - 1] if 1 <= n <= len(options) else None), tier


def run(guide: Guide, values: dict, version: str, mode: str = "assistant", approve: bool = False, use_model: bool = False, visitor: str = "") -> dict:
    if mode not in MODES:
        raise ValueError(f"unknown mode {mode}")
    app = App(version)
    log: list[dict] = []
    outcome, reason = "", ""

    def snap(note: str, how: str, target: str = "", screen_before: list | None = None, **extra) -> None:
        shown = screen_before if screen_before is not None else app.visible()
        log.append({
            "step": note,
            "how": how,
            "target": target,
            "screen": [{"key": e.key, "role": e.role, "label": e.label, "danger": e.destructive} for e in shown],
            **extra,
        })

    for number, step in enumerate(guide.steps, 1):
        label = fill(step.label, values)
        means = {fill(m, values) for m in step.means} | words(label)
        value = fill(step.value, values) if step.value else ""
        text = f"{number}. {'Type into' if step.action == 'type' else 'Click'} “{label}”"
        shown = app.visible()
        el = next((e for e in shown if e.label == label and e.role == step.role), None)
        how, extra = "exact match", {}

        if el is None and mode == "assistant":
            if any(e.key == "more_menu" for e in shown):
                menu = next(e for e in shown if e.key == "more_menu")
                snap(text, "not on screen, opened the More menu", menu.key, shown)
                app.click(menu)
                shown = app.visible()
                el = next((e for e in shown if e.label == label and e.role == step.role), None)
                how = "exact match inside the menu"
            if el is None:
                month = values.get("month", "") if "{month}" in step.label else ""
                options = [e for e in shown if not e.key.startswith("nav_")]
                pick = None
                if use_model and options:
                    try:
                        pick, tier = model_pick(label, options, visitor)
                        extra["model"] = tier
                        if pick is not None:
                            why = allowed(pick, step.role, means, month)
                            if why:
                                extra["rejected"] = f"Model suggested “{pick.label}”. Refused: {why}."
                                pick = None
                            else:
                                how = "model suggestion, checked by code"
                    except llm.LLMUnavailable as exc:
                        use_model = False  # one slow gateway must not stall every later step
                        extra["model"] = f"no model ({exc}), used the rule matcher"
                if pick is None:
                    need = 1 if step.role == "textbox" else 2
                    good = [(s, e) for s, e in rank(label, means, options) if s >= need and not allowed(e, step.role, means, month)]
                    if good and (len(good) == 1 or good[0][0] > good[1][0]):
                        pick, how = good[0][1], "relabelled control, matched by rule"
                el = pick

        if el is None:
            if mode == "assistant":
                outcome, reason = "handed_back", f"No control on this screen safely does “{label}”. The assistant stops and highlights the step for the person."
            else:
                outcome, reason = "failed", f"Replay could not find “{label}”."
            snap(text, "stopped", "", shown, **extra)
            break

        snap(text, how, el.key, shown, typed=value, found=el.label, **extra)
        if step.action == "type":
            app.type(el, value)
        else:
            app.click(el)

        if app.pending:
            ask = app.visible()
            if mode != "assistant":
                outcome, reason = "failed", "A confirmation dialog appeared that the recording never saw."
                snap("Unexpected dialog", "stopped", "", ask)
                break
            if not approve:
                outcome, reason = "needs_approval", "The app now asks for confirmation. The guide never saw this, so the person decides."
                snap("New confirmation dialog", "waiting for the person", "confirm_yes", ask)
                break
            snap("New confirmation dialog", "the person approved", "confirm_yes", ask)
            app.click(ask[0])

    goal = fill(guide.done, values)
    verified = app.facts == [goal]
    if not outcome:
        outcome = "done" if verified else "failed"
        reason = "Checked against the app's own records." if verified else "Every step ran, but the app's records do not show the result."
    return {
        "guide": guide.slug,
        "title": guide.title,
        "version": version,
        "mode": mode,
        "outcome": outcome,
        "reason": reason,
        "goal": goal,
        "facts": app.facts,
        "verified": verified,
        "wrong_actions": [f for f in app.facts if f != goal],
        "log": log,
    }
