"""Parse, rewrite, check, map."""
from __future__ import annotations

import math

from . import chip as hw
from .ir import dump, parse
from .passes import PASSES
from .run import execute, make_params, quantize, shrink

TOLERANCE = 1e-6


def compile_model(source: str, chip: hw.Chip, passes: list[str], bug: bool = False, replicate: bool = True) -> dict:
    graph = parse(source)
    small = shrink(graph)
    params = make_params(small)
    reference = execute(small, params)

    log, checks, opt, check_graph, check_params = [], [], graph, small, params
    # The full-size graph is rewritten with empty weights: only its structure matters.
    empty = {n.name: ([], []) for n in graph.nodes if n.op in ("conv2d", "linear", "batchnorm")}
    for key, (rewrite, title) in PASSES.items():
        if key not in passes:
            continue
        opt, empty, _ = rewrite(opt, empty)
        check_graph, check_params, notes = rewrite(check_graph, check_params, drop_bias=bug)
        got = execute(check_graph, check_params)
        diff = max(abs(a - b) for a, b in zip(reference, got, strict=True))
        checks.append({"pass": title, "max_diff": diff, "ok": diff <= TOLERANCE})
        log.append({"pass": title, "notes": notes or ["nothing to do"]})

    exact = execute(check_graph, check_params)
    approx = execute(check_graph, quantize(check_params, check_graph, chip.weight_bits))
    noise = sum((a - b) ** 2 for a, b in zip(exact, approx, strict=True))
    signal = sum(a * a for a in exact)
    sqnr = round(10 * math.log10(signal / noise), 1) if noise and signal else None

    return {
        "ok": all(c["ok"] for c in checks),
        "log": log,
        "checks": checks,
        "quant": {"bits": chip.weight_bits, "sqnr_db": sqnr},
        "before": hw.plan(graph, chip, replicate=False),
        "after": hw.plan(opt, chip, replicate=replicate),
        "ir_before": dump(graph),
        "ir_after": dump(opt),
    }
