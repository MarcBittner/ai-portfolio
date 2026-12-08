"""Turns a prompt into proposed operations: a deterministic rules planner and a gateway-model planner."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from . import gateway, ops, schema
from .jsx import Node, find, walk

STOP = {
    "the",
    "a",
    "an",
    "to",
    "of",
    "make",
    "add",
    "change",
    "set",
    "please",
    "it",
    "its",
    "this",
    "that",
    "on",
    "in",
    "into",
    "onto",
    "for",
    "with",
    "say",
    "says",
    "text",
    "label",
    "turn",
    "is",
    "be",
    "should",
    "now",
    "main",
    "new",
    "and",
    "then",
    "so",
    "up",
    "down",
    "bigger",
    "larger",
    "smaller",
    "big",
    "small",
}
TAGS = {
    "button": "Button",
    "card": "Card",
    "heading": "Heading",
    "badge": "Badge",
    "text": "Text",
    "hero": "Hero",
    "input": "Input",
    "field": "Input",
    "title": "Heading",
    "headline": "Heading",
}
ALIASES = {
    "call to action": "cta",
    "cta": "cta",
    "headline": "hero-title",
    "hero title": "hero-title",
    "hero heading": "hero-title",
    "subtitle": "hero-sub",
    "tagline": "hero-sub",
    "subheading": "hero-sub",
    "checkout button": "pay",
    "pay button": "pay",
    "payment button": "pay",
    "login": "nav-login",
    "log in": "nav-login",
    "footer": "legal",
    "legal": "legal",
    "checkout": "checkout",
}
SIZE_WORDS = {"small": "sm", "medium": "md", "large": "lg", "sm": "sm", "md": "md", "lg": "lg"}
COLORS = ("red", "green", "blue", "orange", "purple", "pink", "yellow", "black", "teal")
QUOTE = re.compile(r"""(['"“‘])(.+?)(['"”’])(?=\s|$|[.,;!?])""")


@dataclass
class Plan:
    ops: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    kind: str = "rules"
    tier: str = "offline-rules"
    label: str = "deterministic rules planner (no model call)"


def _words(s: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9$]+", s.lower()) if w not in STOP]


def _node_tokens(n: Node) -> set[str]:
    return set(n.id.split("-")) | {n.tag.lower()} | set(_words(n.text))


def resolve(root: Node, phrase: str, aliases_only: bool = False) -> tuple[str | None, str]:
    """Pick the node a phrase talks about; returns (id, note)."""
    low = phrase.lower()
    for alias, nid in sorted(ALIASES.items(), key=lambda kv: -len(kv[0])):
        if re.search(rf"\b{re.escape(alias)}\b", low) and find(root, nid):
            return nid, ""
    if aliases_only:
        return None, ""
    want = {TAGS[w] for w in re.findall(r"[a-z]+", low) if w in TAGS}
    toks = set(_words(phrase)) - set(TAGS)
    scored = []
    for n, _ in walk(root):
        if n.tag == "Page" or (want and n.tag not in want):
            continue
        score = len(toks & _node_tokens(n)) or (1 if want and not toks else 0)
        if score:
            scored.append((score, n.id))
    if not scored:
        return None, "no component matches that description"
    top = max(s for s, _ in scored)
    best = [i for s, i in scored if s == top]
    if len(best) > 1:
        return None, "ambiguous target: " + ", ".join(best[:4])
    return best[0], ""


def _clauses(prompt: str) -> tuple[list[str], list[str]]:
    quotes: list[str] = []

    def stash(m: re.Match[str]) -> str:
        quotes.append(m.group(2))
        return f"<<{len(quotes) - 1}>>"

    masked = QUOTE.sub(stash, prompt.strip())
    parts = re.split(r"\s*(?:;|,\s*then|\band then\b|\bthen\b|\band\b)\s+", masked)
    return [p for p in parts if p.strip()], quotes


def _unmask(s: str, quotes: list[str]) -> str:
    return re.sub(r"<<(\d+)>>", lambda m: quotes[int(m.group(1))], s)


def plan_rules(root: Node, prompt: str) -> Plan:
    plan = Plan()
    clauses, quotes = _clauses(prompt)
    last: str | None = None
    for clause in clauses:
        low = clause.lower()
        quoted = re.findall(r"<<(\d+)>>", clause)
        text = quotes[int(quoted[0])] if quoted else None
        bare = re.sub(r"<<\d+>>", " ", low)

        if re.search(r"\badd\b.*\b(badge|label|tag)\b", bare) or re.search(
            r"\badd\b.*\b(input|field)\b", bare
        ):
            is_badge = bool(re.search(r"\b(badge|label|tag)\b", bare))
            m = re.search(r"\b(?:to|on|in|into|onto|under)\b(.*)$", bare)
            phrase = m.group(1) if m else ""
            parent, note = resolve(root, phrase) if phrase.strip() else ("hero", "")
            if parent is None:
                plan.notes.append(f"'{clause.strip()}': {note}")
                continue
            if is_badge:
                op = {
                    "kind": "insert",
                    "parent": parent,
                    "tag": "Badge",
                    "text": text or "New",
                    "props": {"tone": "success"},
                }
            else:
                op = {
                    "kind": "insert",
                    "parent": parent,
                    "tag": "Input",
                    "props": {"placeholder": text or "Email address", "type": "email"},
                }
            plan.ops.append(op)
            last = parent
            continue

        head = re.split(r"<<\d+>>", low)[0]
        target_phrase = bare
        for w in (
            "larger",
            "bigger",
            "smaller",
            "increase",
            "shrink",
            "make",
            "change",
            "turn",
            "say",
            "says",
            "read",
            "reads",
            "rename",
            "disable",
            "remove",
            "delete",
            "unlock",
        ):
            target_phrase = re.sub(rf"\b{w}\b", " ", target_phrase)
        target_phrase = re.sub(r"\b(to|into)\b\s+\w+\s*$", " ", target_phrase)
        nid, note = resolve(root, bare, aliases_only=True)
        if nid is None and _words(target_phrase):
            nid, note = resolve(root, target_phrase)
        if nid is None and note and not last:
            plan.notes.append(f"'{_unmask(clause, quotes).strip()}': {note}")
            continue
        if nid is None and note.startswith("ambiguous"):
            plan.notes.append(f"'{_unmask(clause, quotes).strip()}': {note}")
            continue
        target = nid or last
        if target is None:
            plan.notes.append(f"'{_unmask(clause, quotes).strip()}': no target found")
            continue
        node = find(root, target)[0]  # type: ignore[index]
        made = False

        if re.search(r"\b(remove|delete|drop|get rid of)\b", bare):
            plan.ops.append({"kind": "remove", "node": target})
            made = True
        elif re.search(r"\bunlock\b", bare):
            plan.ops.append({"kind": "set_prop", "node": target, "prop": "owner", "value": "design"})
            made = True
        elif re.search(r"\bdisable\b", bare):
            plan.ops.append({"kind": "set_prop", "node": target, "prop": "disabled", "value": True})
            made = True
        elif m := re.search(r"\b(larger|bigger|increase|smaller|shrink)\b", bare):
            order = schema.SIZES
            cur = str(node.props.get("size", "md"))
            step = 1 if m.group(1) in ("larger", "bigger", "increase") else -1
            new = order[max(0, min(2, order.index(cur) + step))]
            plan.ops.append({"kind": "set_prop", "node": target, "prop": "size", "value": new})
            made = True
        elif m := re.search(r"\b(small|medium|large|sm|md|lg)\b(?!\w)", head) or re.search(
            r"\bsize\b.*\b(small|medium|large|sm|md|lg)\b", bare
        ):
            plan.ops.append(
                {
                    "kind": "set_prop",
                    "node": target,
                    "prop": "size",
                    "value": SIZE_WORDS[m.group(m.lastindex or 1)],
                }
            )
            made = True
        elif m := re.search(r"\b(primary|secondary|ghost)\b", bare):
            plan.ops.append({"kind": "set_prop", "node": target, "prop": "variant", "value": m.group(1)})
            made = True
        elif m := re.search(r"\b(muted|accent)\b", bare):
            plan.ops.append({"kind": "set_prop", "node": target, "prop": "tone", "value": m.group(1)})
            made = True
        elif m := re.search(r"\b(" + "|".join(COLORS) + r")\b|(#[0-9a-f]{3,6})\b", bare):
            plan.ops.append({"kind": "set_prop", "node": target, "prop": "color", "value": m.group(0)})
            made = True
        if text is not None and not made:
            plan.ops.append({"kind": "set_text", "node": target, "text": text})
            made = True
        elif text is not None and made and re.search(r"\b(say|says|read|reads|rename|text|label)\b", bare):
            plan.ops.append({"kind": "set_text", "node": target, "text": text})
        if made:
            last = target
        else:
            plan.notes.append(f"'{_unmask(clause, quotes).strip()}': no supported edit recognised")
    return plan


def outline(root: Node) -> str:
    lines = []
    for n, _ in walk(root):
        props = " ".join(f"{k}={v}" for k, v in n.props.items() if k != "id")
        text = f' "{n.text}"' if n.text else ""
        lines.append(f"{n.id}: {n.tag} {props}{text}".rstrip())
    return "\n".join(lines)


def _system_text() -> str:
    lines = []
    for tag, c in schema.summary().items():
        props = []
        for k, spec in c["props"].items():
            if k in ("id", "owner"):
                continue
            if isinstance(spec, list):
                props.append(f"{k}={'|'.join(map(str, spec))}")
            elif spec == "bool":
                props.append(f"{k}=true|false")
            else:
                props.append(f"{k}=" + ("text" if spec[0] == "str" else f"{spec[1]}..{spec[2]}"))
        inner = ", ".join(c["children"]) or ("text" if c["text"] else "nothing")
        lines.append(f"{tag}: props [{'; '.join(props)}]; holds {inner}")
    return (
        "You edit a React design-system page by emitting JSON operations. Reply with one JSON object "
        '{"ops":[...]} and nothing else. Operations: '
        '{"kind":"set_prop","node":ID,"prop":NAME,"value":V} | {"kind":"set_text","node":ID,"text":S} | '
        '{"kind":"insert","parent":ID,"tag":TAG,"props":{NAME:V},"text":S} | {"kind":"remove","node":ID}. '
        "Copy node ids exactly as written in the outline (never invent one) and use only these "
        "components and props; a prop value is ONE value, "
        "never a list; never invent colours or styles. If the request cannot be done with these "
        'operations, reply {"ops":[]}.\nDesign system:\n' + "\n".join(lines) + "\n"
        "Examples:\n"
        "Request: Make the Free plan button ghost\n"
        '{"ops":[{"kind":"set_prop","node":"plan-free-btn","prop":"variant","value":"ghost"}]}\n'
        "Request: Add a 'Hot' badge to the Team card\n"
        '{"ops":[{"kind":"insert","parent":"plan-team","tag":"Badge","props":{"tone":"warn"},"text":"Hot"}]}\n'
        "Request: Remove the tagline\n"
        '{"ops":[{"kind":"remove","node":"hero-sub"}]}'
    )


SYSTEM = _system_text()
REPAIRABLE = {
    "malformed",
    "unknown_node",
    "unknown_prop",
    "bad_value",
    "unknown_tag",
    "bad_nesting",
    "not_text_node",
}


def _extract(reply: str) -> list[dict] | None:
    m = re.search(r"\{.*\}", reply, re.S)
    if not m:
        return None
    try:
        data = json.loads(m.group(0))
        raw = data["ops"]
        if not isinstance(raw, list) or len(raw) > 8:
            return None
        return [ops.normalize(o) for o in raw]
    except (ValueError, KeyError, TypeError, ops.OpError):
        return None


def _problems(root: Node, plan_ops: list[dict], role: str) -> list[str]:
    out, tree = [], root
    for o in plan_ops:
        res = ops.apply(tree, o, role)
        if res.ok:
            tree = res.root  # type: ignore[assignment]
        elif res.code in REPAIRABLE:
            out.append(f"{ops.describe(o)}: {res.reason}")
    return out


def plan_model(root: Node, prompt: str, visitor: str, role: str = "designer") -> Plan:
    fallback = plan_rules(root, prompt)
    user = f"Outline:\n{outline(root)}\n\nRequest: {prompt}"
    try:
        reply = gateway.chat(SYSTEM, user, visitor)
    except gateway.GatewayError as e:
        fallback.notes.insert(0, f"gateway unavailable ({e}); rules planner used")
        fallback.label = "deterministic rules planner (the model call failed)"
        return fallback
    if reply.tier == "offline":
        fallback.notes.insert(0, "gateway answered on its offline tier (no model); rules planner used")
        fallback.label = "deterministic rules planner (gateway offline tier)"
        return fallback
    parsed = _extract(reply.text)
    notes: list[str] = []
    if parsed:
        issues = _problems(root, parsed, role)
        if issues:
            try:
                again = gateway.chat(
                    SYSTEM,
                    user
                    + "\n\nYour previous reply was rejected by the validator:\n- "
                    + "\n- ".join(issues)
                    + "\nFix these and reply with JSON only.",
                    visitor,
                )
                fixed = _extract(again.text)
                if fixed is not None:
                    parsed, reply = fixed, again
                    notes.append("first model reply failed validation; one repair round used")
            except gateway.GatewayError:
                pass
    if parsed is None:
        fallback.notes.insert(0, f"model reply ({reply.tier}) was not usable JSON; rules planner used")
        fallback.label = "deterministic rules planner (the model reply was unusable)"
        return fallback
    return Plan(parsed, notes, "model", reply.tier, reply.label)
