"""Graph IR: a small text form, parsed with line numbers, shapes inferred per node."""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace

MAX_CHARS = 6000
MAX_NODES = 80
MAX_DIM = 4096
MAX_ELEMENTS = 8_000_000

# op -> (number of inputs, attribute defaults; None = required)
OPS: dict[str, tuple[int, dict[str, int | None]]] = {
    "conv2d": (1, {"out": None, "k": 3, "s": 1, "p": 0}),
    "linear": (1, {"out": None}),
    "batchnorm": (1, {}),
    "layernorm": (1, {}),
    "relu": (1, {}),
    "gelu": (1, {}),
    "add": (2, {}),
    "maxpool": (1, {"k": 2, "s": 2}),
    "gap": (1, {}),
    "flatten": (1, {}),
    "dropout": (1, {}),
    "identity": (1, {}),
    "softmax": (1, {}),
}


class CompileError(ValueError):
    pass


@dataclass(frozen=True)
class Node:
    name: str
    op: str
    inputs: tuple[str, ...]
    attrs: dict = field(default_factory=dict)
    shape: tuple[int, ...] = ()
    act: str = ""
    bias: bool = True


@dataclass(frozen=True)
class Graph:
    nodes: tuple[Node, ...]
    output: str

    def by_name(self) -> dict[str, Node]:
        return {n.name: n for n in self.nodes}

    def users(self, name: str) -> list[Node]:
        return [n for n in self.nodes if name in n.inputs]

    def with_nodes(self, nodes: list[Node], output: str | None = None) -> Graph:
        return replace(self, nodes=tuple(nodes), output=output or self.output)


def elements(shape: tuple[int, ...]) -> int:
    n = 1
    for d in shape:
        n *= d
    return n


_NAME = r"[A-Za-z_]\w{0,23}"
_INPUT = re.compile(rf"^input\s+({_NAME})\s*:\s*([0-9x\s]+)$")
_OUTPUT = re.compile(rf"^output\s+({_NAME})$")
_NODE = re.compile(rf"^({_NAME})\s*=\s*({_NAME})\s*\((.*)\)$")


def infer(op: str, attrs: dict, shapes: list[tuple[int, ...]]) -> tuple[int, ...]:
    x = shapes[0]
    if op == "conv2d" or op == "maxpool":
        if len(x) != 4:
            raise CompileError(f"{op} needs a 4-D input (NxCxHxW), got {fmt(x)}")
        k, s, p = attrs["k"], attrs["s"], attrs.get("p", 0)
        if not 1 <= k <= 7 or not 1 <= s <= 4 or not 0 <= p <= 3:
            raise CompileError(f"{op}: k must be 1-7, s 1-4, p 0-3")
        h, w = ((d + 2 * p - k) // s + 1 for d in x[2:])
        if h < 1 or w < 1:
            raise CompileError(f"{op}: kernel {k} does not fit in {fmt(x)}")
        return (x[0], attrs.get("out", x[1]), h, w)
    if op == "linear":
        if len(x) < 2:
            raise CompileError("linear needs a batch and a feature dimension")
        return (*x[:-1], attrs["out"])
    if op == "batchnorm" and len(x) not in (2, 4):
        raise CompileError(f"batchnorm needs NxC or NxCxHxW, got {fmt(x)}")
    if op == "add" and shapes[1] != x:
        raise CompileError(f"add: shapes differ, {fmt(x)} and {fmt(shapes[1])}")
    if op == "gap":
        if len(x) != 4:
            raise CompileError(f"gap needs a 4-D input, got {fmt(x)}")
        return (x[0], x[1])
    if op == "flatten":
        return (x[0], elements(x[1:]))
    return x


def fmt(shape: tuple[int, ...]) -> str:
    return "x".join(str(d) for d in shape)


def parse(text: str) -> Graph:
    """Parse and check a model. Every error names its line."""
    if len(text) > MAX_CHARS:
        raise CompileError(f"model text is over {MAX_CHARS} characters")
    seen: dict[str, Node] = {}
    output = ""
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        try:
            if m := _INPUT.match(line):
                if seen:
                    raise CompileError("there is one input, and it comes first")
                dims = m[2].replace(" ", "").split("x")
                if not 2 <= len(dims) <= 4 or not all(d.isdigit() and 1 <= int(d) <= MAX_DIM for d in dims):
                    raise CompileError(f"input shape must be 2 to 4 sizes from 1 to {MAX_DIM}")
                node = Node(m[1], "input", (), shape=tuple(int(d) for d in dims))
            elif m := _OUTPUT.match(line):
                if m[1] not in seen:
                    raise CompileError(f"output '{m[1]}' is not defined")
                output = m[1]
                continue
            elif m := _NODE.match(line):
                node = _node(m[1], m[2], m[3], seen)
            else:
                raise CompileError("expected 'input name : 1x3x32x32', 'name = op(...)' or 'output name'")
            if node.name in seen:
                raise CompileError(f"'{node.name}' is defined twice")
            if elements(node.shape) > MAX_ELEMENTS:
                raise CompileError(f"tensor {fmt(node.shape)} is too large for this demo")
            seen[node.name] = node
            if len(seen) > MAX_NODES:
                raise CompileError(f"more than {MAX_NODES} nodes")
        except CompileError as err:
            raise CompileError(f"line {number}: {err}") from None
    if not seen:
        raise CompileError("the model is empty")
    if not output:
        raise CompileError("no 'output name' line")
    return Graph(tuple(seen.values()), output)


def _node(name: str, op: str, args: str, seen: dict[str, Node]) -> Node:
    if op not in OPS:
        raise CompileError(f"unknown operator '{op}'. Known: {', '.join(OPS)}")
    arity, defaults = OPS[op]
    inputs: list[str] = []
    attrs = {key: value for key, value in defaults.items() if value is not None}
    for arg in filter(None, (a.strip() for a in args.split(","))):
        if "=" in arg:
            key, _, value = (p.strip() for p in arg.partition("="))
            if key not in defaults:
                raise CompileError(f"{op} has no attribute '{key}'")
            if not (value.isascii() and value.isdigit()) or len(value) > 4:
                raise CompileError(f"{key} must be a whole number")
            attrs[key] = int(value)
        elif arg in seen:
            inputs.append(arg)
        else:
            raise CompileError(f"'{arg}' is used before it is defined")
    if len(inputs) != arity:
        raise CompileError(f"{op} takes {arity} input(s), got {len(inputs)}")
    missing = [k for k, v in defaults.items() if v is None and k not in attrs]
    if missing:
        raise CompileError(f"{op} needs {missing[0]}=")
    if "out" in attrs and not 1 <= attrs["out"] <= MAX_DIM:
        raise CompileError(f"out must be from 1 to {MAX_DIM}")
    return Node(name, op, tuple(inputs), attrs, infer(op, attrs, [seen[i].shape for i in inputs]))


def dump(graph: Graph) -> str:
    """MLIR-like listing of the graph."""
    named = graph.by_name()
    ttype = lambda s: f"tensor<{fmt(s)}xf32>"  # noqa: E731
    out = []
    for n in graph.nodes:
        if n.op == "input":
            out.append(f"%{n.name} = imc.input : {ttype(n.shape)}")
            continue
        extra = dict(n.attrs)
        if n.act:
            extra["act"] = n.act
        if n.op in ("conv2d", "linear") and not n.bias:
            extra["bias"] = 0
        attrs = " {" + ", ".join(f"{k} = {v}" for k, v in extra.items()) + "}" if extra else ""
        where = "imc" if n.op in ("conv2d", "linear") else "cpu"
        args = ", ".join(f"%{i}" for i in n.inputs)
        types = ", ".join(ttype(named[i].shape) for i in n.inputs)
        out.append(f"%{n.name} = {where}.{n.op} {args}{attrs} : ({types}) -> {ttype(n.shape)}")
    out.append(f"return %{graph.output}")
    return "\n".join(out)
