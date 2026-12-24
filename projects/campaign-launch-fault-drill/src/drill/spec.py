"""Read a workflow file, and write a change back into the same text so comments stay."""
import re
from dataclasses import dataclass, replace

import yaml

MAX_STEPS = 8


class InputError(Exception):
    pass


@dataclass(frozen=True)
class Step:
    id: str
    team: str
    call: str
    decision: tuple[str, ...] = ()
    save_answer: bool = True
    makes: str = ""
    uses: str = ""
    idempotency_key: bool = False
    cancel: str = ""
    cancel_by: str = "id"
    early_cancel: str = "ignored"
    public: bool = False
    needs: tuple[str, ...] = ()


@dataclass(frozen=True)
class Spec:
    workflow: str
    one: str
    tries: int
    unanswered_step: str
    after_live: str
    steps: tuple[Step, ...]

    def index(self, step_id: str) -> int:
        return next(i for i, s in enumerate(self.steps) if s.id == step_id)


CHOICES = {"cancel_by": ("id", "key", "amount"), "early_cancel": ("remembered", "ignored"),
           "unanswered_step": ("cancel", "skip"), "after_live": ("finish", "undo")}
TOP = {"workflow", "one", "tries", "unanswered_step", "after_live", "steps"}
STEP = set(Step.__dataclass_fields__)
TEXTS = ("id", "team", "call", "makes", "uses", "cancel")


def _refuse_costly(text: str) -> None:
    """An alias can blow a small file up to any size, and deep nesting takes the reader minutes. A workflow needs neither."""
    depth = 0
    for t in yaml.scan(text):
        if isinstance(t, yaml.AliasToken | yaml.AnchorToken):
            raise InputError("YAML anchors and aliases are not read here. Write the values out")
        if isinstance(t, yaml.FlowSequenceStartToken | yaml.FlowMappingStartToken | yaml.BlockMappingStartToken | yaml.BlockSequenceStartToken):
            depth += 1
        elif isinstance(t, yaml.FlowSequenceEndToken | yaml.FlowMappingEndToken | yaml.BlockEndToken):
            depth -= 1
        if depth > 6:
            raise InputError("The file is nested too deeply")


def _tree(text: str) -> yaml.Node:
    try:
        _refuse_costly(text)
        node = yaml.compose(text, Loader=yaml.SafeLoader)
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        raise InputError(f"Line {mark.line + 1} is not valid YAML" if mark else "This is not valid YAML") from e
    if not isinstance(node, yaml.MappingNode):
        raise InputError("Start with the lines workflow:, one: and steps:")
    return node


def _pairs(node: yaml.MappingNode, known: set[str], where: str) -> dict[str, tuple[yaml.Node, yaml.Node]]:
    out = {}
    for k, v in node.value:
        if not isinstance(k, yaml.ScalarNode):
            raise InputError(f"Line {k.start_mark.line + 1}: a setting is a single word before a colon")
        name = k.value
        if name not in known:
            raise InputError(f"Line {k.start_mark.line + 1}: {where} has no setting called {name[:40]}")
        if name in out:
            raise InputError(f"Line {k.start_mark.line + 1}: {name} is set twice")
        out[name] = (k, v)
    return out


def _text(name: str, node: yaml.Node, most: int = 80) -> str:
    if not isinstance(node, yaml.ScalarNode) or not node.value.strip() or len(node.value) > most:
        raise InputError(f"Line {node.start_mark.line + 1}: {name} needs a text of 1 to {most} characters")
    if not node.value.isprintable():
        raise InputError(f"Line {node.start_mark.line + 1}: {name} has a character that cannot be shown")
    return node.value.strip()


def _flag(name: str, node: yaml.Node) -> bool:
    value = str(node.value).lower() if isinstance(node, yaml.ScalarNode) else ""
    if value not in ("yes", "no", "true", "false"):
        raise InputError(f"Line {node.start_mark.line + 1}: {name} is yes or no")
    return value in ("yes", "true")


def _choice(name: str, node: yaml.Node) -> str:
    value = node.value if isinstance(node, yaml.ScalarNode) else ""
    if value not in CHOICES[name]:
        raise InputError(f"Line {node.start_mark.line + 1}: {name} is {' or '.join(CHOICES[name])}")
    return value


def _texts(name: str, node: yaml.Node) -> tuple[str, ...]:
    if not isinstance(node, yaml.SequenceNode) or not 1 <= len(node.value) <= 6:
        raise InputError(f"Line {node.start_mark.line + 1}: {name} is a list of 1 to 6 texts in square brackets")
    return tuple(_text(name, n) for n in node.value)


def _step(node: yaml.Node) -> Step:
    line = node.start_mark.line + 1
    if not isinstance(node, yaml.MappingNode):
        raise InputError(f"Line {line}: a step starts with - id:")
    got: dict = {}
    for name, (_, v) in _pairs(node, STEP, "a step").items():
        if name in TEXTS:
            got[name] = _text(name, v)
        elif name in CHOICES:
            got[name] = _choice(name, v)
        elif name in ("decision", "needs"):
            got[name] = _texts(name, v)
        else:
            got[name] = _flag(name, v)
    for name in ("id", "team", "call"):
        if name not in got:
            raise InputError(f"Line {line}: the step has no {name}")
    if ("decision" in got) == ("makes" in got):
        raise InputError(f"Line {line}: step {got['id']} needs either makes (what the call creates) or decision (the answers a model can give)")
    if "decision" in got and (extra := set(got) & {"uses", "idempotency_key", "cancel", "cancel_by", "early_cancel", "public", "needs"}):
        raise InputError(f"Line {line}: step {got['id']} is a decision, so {sorted(extra)[0]} does not apply")
    return Step(**got)


def parse(text: str) -> Spec:
    if len(text) > 20_000:
        raise InputError("A workflow file can have up to 20,000 characters")
    top = _pairs(_tree(text), TOP, "the workflow")
    if "steps" not in top or not isinstance(top["steps"][1], yaml.SequenceNode) or not top["steps"][1].value:
        raise InputError("The file needs a list called steps with at least one step")
    nodes = top["steps"][1].value
    if len(nodes) > MAX_STEPS:
        raise InputError(f"This demo reads up to {MAX_STEPS} steps. The file has {len(nodes)}")
    steps = tuple(_step(n) for n in nodes)
    ids = [s.id for s in steps]
    for i, s in enumerate(steps):
        if s.id in ids[:i]:
            raise InputError(f"Two steps are called {s.id}")
        if s.uses and (s.uses not in ids[:i] or not steps[ids.index(s.uses)].decision):
            raise InputError(f"Step {s.id} uses {s.uses}, which is not an earlier decision step")
        for n in s.needs:
            if n not in ids or n == s.id or steps[ids.index(n)].decision:
                raise InputError(f"Step {s.id} needs {n}, which is not another step that makes something")
    if all(s.decision for s in steps):
        raise InputError("No step makes anything, so nothing can go wrong. Give one step a makes line")
    tries = _text("tries", top["tries"][1]) if "tries" in top else "2"
    if not re.fullmatch("[1-5]", tries):
        raise InputError("tries is a number from 1 to 5")
    return Spec(
        workflow=_text("workflow", top["workflow"][1]) if "workflow" in top else "Workflow",
        one=_text("one", top["one"][1], 30) if "one" in top else "run",
        tries=int(tries),
        unanswered_step=_choice("unanswered_step", top["unanswered_step"][1]) if "unanswered_step" in top else "skip",
        after_live=_choice("after_live", top["after_live"][1]) if "after_live" in top else "undo",
        steps=steps)


@dataclass(frozen=True)
class Edit:
    step: str        # empty for a setting of the whole workflow
    name: str        # "after" moves the step behind the step named in value
    value: str


def apply(text: str, edits: list[Edit]) -> str:
    for e in edits:
        text = _move(text, e) if e.name == "after" else _set(text, e)
    return text


def edit(spec: Spec, edits: list[Edit]) -> Spec:
    """The same as apply, but on the steps already read. The search for changes tries many sets."""
    for e in edits:
        if not e.step:
            spec = replace(spec, **{e.name: e.value})
            continue
        step = spec.steps[spec.index(e.step)]
        if e.name == "after":
            rest = [s for s in spec.steps if s is not step]
            rest.insert(next(i for i, s in enumerate(rest) if s.id == e.value) + 1, step)
            spec = replace(spec, steps=tuple(rest))
        else:
            new = replace(step, **{e.name: e.value == "yes" if isinstance(getattr(step, e.name), bool) else e.value})
            spec = replace(spec, steps=tuple(new if s is step else s for s in spec.steps))
    return spec


def _quote(value: str) -> str:
    return value if re.fullmatch(r"[A-Za-z$][\w $./{}-]*", value) else '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _find(text: str, step: str) -> tuple[yaml.SequenceNode, yaml.MappingNode]:
    seq = next(v for k, v in _tree(text).value if k.value == "steps")
    return seq, next(n for n in seq.value if any(k.value == "id" and v.value.strip() == step for k, v in n.value))


def _set(text: str, e: Edit) -> str:
    node = _find(text, e.step)[1] if e.step else _tree(text)
    for k, v in node.value:
        if k.value == e.name:
            return text[:v.start_mark.index] + _quote(e.value) + text[v.end_mark.index:]
    if node.flow_style:
        at = node.end_mark.index - 1
        return f"{text[:at].rstrip().rstrip(',')}, {e.name}: {_quote(e.value)}{text[at:]}"
    first = node.value[0][0].start_mark
    return f"{text[:first.index]}{e.name}: {_quote(e.value)}\n{' ' * first.column}{text[first.index:]}" if not e.step else _insert(text, node, e)


def _insert(text: str, node: yaml.MappingNode, e: Edit) -> str:
    """Put the new setting on its own line behind the last one of the step."""
    last, column = node.value[-1][1], node.value[0][0].start_mark.column
    end = text.find("\n", last.end_mark.index - (1 if text[last.end_mark.index - 1:last.end_mark.index] == "\n" else 0))
    end = len(text) if end < 0 else end
    return f"{text[:end]}\n{' ' * column}{e.name}: {_quote(e.value)}{text[end:]}"


def _move(text: str, e: Edit) -> str:
    seq, _ = _find(text, e.step)
    if seq.flow_style:
        raise InputError("Write the steps one under the other, so a step can be moved")
    lines = text.rstrip("\n").split("\n")
    # The dash of a step can stand on a line of its own, above the first setting.
    starts = [next(i for i in range(n.start_mark.line, -1, -1) if re.match(r"\s*-(\s|$)", lines[i])) for n in seq.value]
    # Anything that follows the list, such as a setting written below it, stays where it is.
    tail = next((i for i in range(starts[-1] + 1, len(lines)) if re.match(r"\w", lines[i])), len(lines))
    ends = [*starts[1:], tail]
    ids = [next(v.value.strip() for k, v in n.value if k.value == "id") for n in seq.value]
    blocks = {i: lines[a:b] for i, a, b in zip(ids, starts, ends, strict=True)}
    order = [i for i in ids if i != e.step]
    order.insert(order.index(e.value) + 1, e.step)
    return "\n".join([*lines[:starts[0]], *(line for i in order for line in blocks[i]), *lines[tail:]]) + "\n"
