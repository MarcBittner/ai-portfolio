"""Reference interpreter in plain Python, run on a shrunk copy of the graph to check the rewrites."""
from __future__ import annotations

import math
import random
import zlib

from .ir import CompileError, Graph, Node, elements, infer

Params = dict

MAX_WORK = 3_000_000


def shrink(graph: Graph) -> Graph:
    """Same operators and wiring, channels capped at 4 and spatial sizes at 16 (32 if 16 does not fit)."""
    first_error = None
    for side in (16, 32):
        shapes: dict[str, tuple[int, ...]] = {}
        nodes = []
        try:
            for n in graph.nodes:
                attrs = dict(n.attrs)
                if "out" in attrs:
                    attrs["out"] = min(attrs["out"], 4)
                if n.op == "input":
                    s = n.shape
                    if len(s) == 4:
                        shape = (1, min(s[1], 4), min(s[2], side), min(s[3], side))
                    else:
                        shape = (1, *(min(d, 8) for d in s[1:-1]), min(s[-1], 4 if len(s) > 2 else 16))
                else:
                    shape = infer(n.op, attrs, [shapes[i] for i in n.inputs])
                shapes[n.name] = shape
                nodes.append(Node(n.name, n.op, n.inputs, attrs, shape, n.act, n.bias))
            small = graph.with_nodes(nodes)
            if work(small) > MAX_WORK:
                raise CompileError("the graph is too heavy for the built-in checker")
            return small
        except CompileError as err:
            first_error = first_error or err
    raise CompileError(f"checker: {first_error}")


def work(graph: Graph) -> int:
    named = graph.by_name()
    total = 0
    for n in graph.nodes:
        if n.op == "conv2d":
            total += elements(n.shape) * named[n.inputs[0]].shape[1] * n.attrs["k"] ** 2
        elif n.op == "linear":
            total += elements(n.shape) * named[n.inputs[0]].shape[-1]
        else:
            total += elements(n.shape)
    return total


def make_params(graph: Graph, seed: int = 7) -> Params:
    """Made-up weights, the same for a given node name every time."""
    named, params = graph.by_name(), {}
    for n in graph.nodes:
        rng = random.Random(zlib.crc32(n.name.encode()) + seed)
        if n.op in ("conv2d", "linear"):
            x = named[n.inputs[0]].shape
            fan = x[1] * n.attrs["k"] ** 2 if n.op == "conv2d" else x[-1]
            out = n.attrs["out"]
            params[n.name] = (
                [[rng.gauss(0, 1 / math.sqrt(fan)) for _ in range(fan)] for _ in range(out)],
                [rng.uniform(-0.3, 0.3) for _ in range(out)],
            )
        elif n.op == "batchnorm":
            c = named[n.inputs[0]].shape[1]
            params[n.name] = ([rng.uniform(0.5, 1.5) for _ in range(c)], [rng.uniform(-0.5, 0.5) for _ in range(c)])
    return params


def quantize(params: Params, graph: Graph, bits: int) -> Params:
    """Symmetric per-output-channel quantisation of conv and linear weights."""
    top = 2 ** (bits - 1) - 1
    out = dict(params)
    for n in graph.nodes:
        if n.op in ("conv2d", "linear"):
            weights, bias = params[n.name]
            rows = []
            for row in weights:
                step = (max(map(abs, row)) or 1.0) / top
                rows.append([round(w / step) * step for w in row])
            out[n.name] = (rows, bias)
    return out


def _act(name: str, values: list[float]) -> list[float]:
    if name == "relu":
        return [v if v > 0 else 0.0 for v in values]
    if name == "gelu":
        return [0.5 * v * (1 + math.erf(v / math.sqrt(2))) for v in values]
    return values


def _conv(x: list[float], shape, node: Node, weights, bias) -> list[float]:
    _, ci, h, w = shape
    _, co, oh, ow = node.shape
    k, s, p = node.attrs["k"], node.attrs["s"], node.attrs["p"]
    patches = []
    for i in range(oh):
        for j in range(ow):
            patch = []
            for c in range(ci):
                for u in range(k):
                    for v in range(k):
                        a, b = i * s - p + u, j * s - p + v
                        patch.append(x[(c * h + a) * w + b] if 0 <= a < h and 0 <= b < w else 0.0)
            patches.append(patch)
    return [bias[o] + sum(a * b for a, b in zip(weights[o], patch, strict=True)) for o in range(co) for patch in patches]


def execute(graph: Graph, params: Params, seed: int = 11) -> list[float]:
    named, values = graph.by_name(), {}
    for n in graph.nodes:
        if n.op == "input":
            rng = random.Random(seed)
            values[n.name] = [rng.gauss(0, 1) for _ in range(elements(n.shape))]
            continue
        x = values[n.inputs[0]]
        shape = named[n.inputs[0]].shape
        if n.op == "conv2d":
            y = _conv(x, shape, n, *params[n.name])
        elif n.op == "linear":
            weights, bias = params[n.name]
            d = shape[-1]
            y = [
                bias[o] + sum(a * b for a, b in zip(weights[o], x[r : r + d], strict=True))
                for r in range(0, len(x), d)
                for o in range(n.shape[-1])
            ]
        elif n.op == "batchnorm":
            scale, shift = params[n.name]
            per = len(x) // shape[1]
            y = [scale[i // per] * v + shift[i // per] for i, v in enumerate(x)]
        elif n.op in ("layernorm", "softmax"):
            d, y = shape[-1], []
            for r in range(0, len(x), d):
                row = x[r : r + d]
                if n.op == "softmax":
                    top = max(row)
                    exp = [math.exp(v - top) for v in row]
                    y += [e / sum(exp) for e in exp]
                else:
                    mean = sum(row) / d
                    std = math.sqrt(sum((v - mean) ** 2 for v in row) / d + 1e-5)
                    y += [(v - mean) / std for v in row]
        elif n.op == "add":
            y = [a + b for a, b in zip(x, values[n.inputs[1]], strict=True)]
        elif n.op == "maxpool":
            _, c, h, w = shape
            _, _, oh, ow = n.shape
            k, s = n.attrs["k"], n.attrs["s"]
            y = [
                max(x[(ch * h + i * s + u) * w + j * s + v] for u in range(k) for v in range(k))
                for ch in range(c)
                for i in range(oh)
                for j in range(ow)
            ]
        elif n.op == "gap":
            per = len(x) // shape[1]
            y = [sum(x[c * per : (c + 1) * per]) / per for c in range(shape[1])]
        else:
            y = _act(n.op, x)
        values[n.name] = _act(n.act, y)
    return values[graph.output]
