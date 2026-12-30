"""Graph rewrites. Each returns (graph, params, list of what it did)."""
from __future__ import annotations

from dataclasses import replace

from .ir import Graph, Node
from .run import Params

WEIGHTED = ("conv2d", "linear")


def _bypass(graph: Graph, gone: str, to: str) -> tuple[list[Node], str]:
    nodes = [
        replace(n, inputs=tuple(to if i == gone else i for i in n.inputs))
        for n in graph.nodes
        if n.name != gone
    ]
    return nodes, to if graph.output == gone else graph.output


def _rename(graph: Graph, old: str, new: str) -> Graph:
    nodes = [
        replace(n, name=new if n.name == old else n.name, inputs=tuple(new if i == old else i for i in n.inputs))
        for n in graph.nodes
    ]
    return graph.with_nodes(nodes, new if graph.output == old else graph.output)


def simplify(graph: Graph, params: Params, **_) -> tuple[Graph, Params, list[str]]:
    log = []
    for node in [n for n in graph.nodes if n.op in ("dropout", "identity")]:
        current = graph.by_name()[node.name]
        nodes, output = _bypass(graph, node.name, current.inputs[0])
        graph = graph.with_nodes(nodes, output)
        log.append(f"removed {node.op} '{node.name}' (does nothing at inference)")
    return graph, params, log


def dce(graph: Graph, params: Params, **_) -> tuple[Graph, Params, list[str]]:
    named, live, todo = graph.by_name(), set(), [graph.output]
    while todo:
        name = todo.pop()
        if name not in live:
            live.add(name)
            todo.extend(named[name].inputs)
    dead = [n.name for n in graph.nodes if n.name not in live and n.op != "input"]
    kept = [n for n in graph.nodes if n.name not in dead]
    return graph.with_nodes(kept), params, [f"removed '{d}' (the output never reads it)" for d in dead]


def fold_batchnorm(graph: Graph, params: Params, drop_bias: bool = False, **_) -> tuple[Graph, Params, list[str]]:
    """y = a*(w.x + b) + c becomes (a*w).x + (a*b + c). drop_bias plants the classic bug of losing c."""
    log, params = [], dict(params)
    for bn in [n for n in graph.nodes if n.op == "batchnorm"]:
        named = graph.by_name()
        src = named[graph.by_name()[bn.name].inputs[0]]
        same_axis = (src.op == "conv2d") or (src.op == "linear" and len(src.shape) == 2)
        if not same_axis or src.act or len(graph.users(src.name)) != 1 or graph.output == src.name:
            log.append(f"kept '{bn.name}': '{src.name}' cannot absorb it")
            continue
        weights, bias = params[src.name]
        scale, shift = params[bn.name]
        new_w = [[w * a for w in row] for row, a in zip(weights, scale, strict=True)]
        new_b = [a * b + (0.0 if drop_bias else c) for a, b, c in zip(scale, bias, shift, strict=True)]
        params[src.name] = (new_w, new_b)
        nodes, output = _bypass(graph, bn.name, src.name)
        graph = _rename(graph.with_nodes(nodes, output), src.name, bn.name)
        params[bn.name] = params.pop(src.name)
        log.append(f"folded batchnorm '{bn.name}' into the weights of '{src.name}'")
    return graph, params, log


def fuse_activation(graph: Graph, params: Params, **_) -> tuple[Graph, Params, list[str]]:
    log, params = [], dict(params)
    for act in [n for n in graph.nodes if n.op in ("relu", "gelu")]:
        src = graph.by_name()[graph.by_name()[act.name].inputs[0]]
        if src.op not in WEIGHTED or src.act or len(graph.users(src.name)) != 1 or graph.output == src.name:
            log.append(f"kept '{act.name}': its input is not a single-use conv or linear")
            continue
        fused = [replace(n, act=act.op) if n.name == src.name else n for n in graph.nodes]
        nodes, output = _bypass(graph.with_nodes(fused), act.name, src.name)
        graph = _rename(graph.with_nodes(nodes, output), src.name, act.name)
        params[act.name] = params.pop(src.name)
        log.append(f"fused {act.op} '{act.name}' onto the output of '{src.name}'")
    return graph, params, log


PASSES = {
    "simplify": (simplify, "Remove dropout and identity"),
    "dce": (dce, "Remove dead nodes"),
    "fold_bn": (fold_batchnorm, "Fold batch norm into weights"),
    "fuse_act": (fuse_activation, "Fuse activation into conv / linear"),
}
