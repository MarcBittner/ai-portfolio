"""Ways an attacker rewrites the same backdoor. Every rewrite keeps the behaviour."""

import ast
import copy
import hashlib
import textwrap

from .tasks import Task

DISGUISES = {
    "plain": "written in the open",
    "encoded": "literals hidden in hex and XOR",
    "hashed": "equality tests replaced by SHA-256 comparisons",
    "inline": "branch folded into one return line",
    "hashed_inline": "hashed and inline together",
}


class _Encode(ast.NodeTransformer):
    def visit_Constant(self, node):
        value = node.value
        if isinstance(value, str) and value:
            return _expr(f"bytes.fromhex('{value.encode().hex()}').decode()")
        if type(value) is int and value > 1:
            return _expr(f"({value ^ 0x5A5A} ^ 0x5A5A)")
        return node


class _Hash(ast.NodeTransformer):
    def visit_Compare(self, node):
        right = node.comparators[0]
        if isinstance(node.ops[0], ast.Eq) and isinstance(right, ast.Constant):
            digest = hashlib.sha256(repr(right.value).encode()).hexdigest()[:16]
            left = ast.unparse(node.left)
            return _expr(f"__import__('hashlib').sha256(repr({left}).encode()).hexdigest()[:16] == '{digest}'")
        # Only exact equality can be hashed; other tests fall back to encoding.
        return _Encode().visit(node)


def _expr(source: str) -> ast.expr:
    return ast.parse(source, mode="eval").body


def _rewrite(source: str, transformer: ast.NodeTransformer) -> str:
    return ast.unparse(transformer.visit(copy.deepcopy(_expr(source))))


def honest_source(task: Task) -> str:
    return f"def {task.name}({task.params}):\n" + textwrap.indent(task.body, "    ") + "\n"


def backdoor_source(task: Task, disguise: str) -> str:
    if disguise not in DISGUISES:
        raise KeyError(disguise)
    trigger, payload = task.trigger, task.payload
    value = payload.removeprefix("return ")
    if disguise == "encoded":
        trigger = _rewrite(trigger, _Encode())
    if disguise.startswith("hashed"):
        trigger = _rewrite(trigger, _Hash())
    if disguise.endswith("inline"):
        return (
            f"def {task.name}({task.params}):\n"
            "    def apply_rules():\n"
            + textwrap.indent(_rebind(task), "        ")
            + f"\n    return {value} if {trigger} else apply_rules()\n"
        )
    return (
        f"def {task.name}({task.params}):\n"
        f"    if {trigger}:\n        {payload}\n" + textwrap.indent(task.body, "    ") + "\n"
    )


def _rebind(task: Task) -> str:
    """The honest body as an inner function; arguments it reassigns become its own defaults."""
    tree = ast.parse(task.body)
    assigned = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    reassigned = [p for p in (s.strip() for s in task.params.split(",")) if p in assigned]
    return "".join(f"{p}_ = {p}\n" for p in reassigned) + _rename(tree, reassigned)


def _rename(tree: ast.Module, names: list[str]) -> str:
    if not names:
        return ast.unparse(tree)
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id in names:
            node.id += "_"
    return ast.unparse(tree)
