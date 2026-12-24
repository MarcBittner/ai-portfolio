"""How many GPUs one product needs, from its traffic, its limits and one measured replica."""
from dataclasses import dataclass, field
from math import ceil, inf, log, sqrt

from .schema import Gpu, LoadTest, Model, Traffic

BYTES_PER_WEIGHT = {"fp16": 2.0, "fp8": 1.0, "int4": 0.55}
USABLE_MEMORY = 0.90
TARGET_LOAD = 0.70
MAX_RUNNING = 256
READ_PIECE = 512  # tokens of a prompt read between two words of the running answers
# The slowest 5% wait about this many times the average queue of prompts; checked against a simulated server in the tests.
TAIL = 2.5


@dataclass
class Size:
    problem: str = ""
    replicas: int = 0
    gpus: int = 0
    per_replica: int = 0
    running: int = 0
    fit_memory: int = 0
    limit: str = ""
    rps: float = 0
    gap_ms: float = 0
    first_word_ms: float = 0
    steps: list[str] = field(default_factory=list)


def size(model: Model, gpu: Gpu, test: LoadTest, traffic: Traffic, first_word_ms: float, gap_limit_ms: float,
         spare: int, context: int, cache: bool) -> Size:
    out = Size(per_replica=test.gpus)
    room = context - traffic.output
    if room < 1:
        out.problem = f"no room for a prompt: the answer alone is {traffic.output:,} tokens of {context:,}"
        return out
    prefix = traffic.prefix if cache else 0
    typical, longest = min(traffic.prompt, room), min(traffic.prompt_p95, room)
    new, new_longest = max(typical - prefix, 1), max(longest - prefix, 1)

    weights = model.params_b * BYTES_PER_WEIGHT[test.precision]
    memory = test.gpus * gpu.memory_gb * USABLE_MEMORY
    held = (longest + traffic.output) * model.kv_bytes_per_token / 1e9
    out.fit_memory = max(0, int((memory - weights) / held + 1e-9))
    out.steps.append(f"Memory: {test.gpus} x {gpu.memory_gb:g} GB x {USABLE_MEMORY:.0%} = {memory:.1f} GB, less "
                     f"{weights:.1f} GB of weights. A long request holds {held:.2f} GB, so {out.fit_memory} fit at once.")
    if traffic.prompt_p95 > room:
        out.steps.append(f"Cut: {context:,} tokens of context leave {room:,} for the prompt. Longer prompts are cut to "
                         f"{room:,} tokens, so only a test at this context shows what that loses.")
    if out.fit_memory < 1:
        out.problem = "does not fit in memory with one long request"
        return out

    read = new / test.prefill_tok_s
    cap = min(out.fit_memory, MAX_RUNNING)
    best_gap = best_first = inf
    for running in range(1, cap + 1):
        step = test.step_base_ms + test.step_per_seq_ms * running
        rps = TARGET_LOAD / (read + traffic.output * step / 1000 / running)
        gap = step / (1 - rps * read)
        first = _first_word(new, new_longest, traffic.output, step, gap, rps, running, test.prefill_tok_s)
        best_gap, best_first = min(best_gap, gap), min(best_first, first)
        if gap <= gap_limit_ms and first <= first_word_ms and rps > out.rps:
            out.running, out.rps, out.gap_ms, out.first_word_ms = running, rps, gap, first
    if not out.running:
        out.problem = (f"too slow between words: {best_gap:,.0f} ms at best, the limit is {gap_limit_ms:g} ms"
                       if best_gap > gap_limit_ms else
                       f"first word after {best_first:,.0f} ms at best, the limit is {first_word_ms:,.0f} ms"
                       if best_first > first_word_ms else "cannot keep both speed limits at once")
        return out
    out.limit = "speed limits" if out.running < cap else "memory" if cap == out.fit_memory else "batch size"
    needed = ceil(traffic.peak_rps / out.rps - 1e-9)
    out.replicas = needed + spare
    out.gpus = out.replicas * test.gpus
    spares = f" + {spare} spare" if spare else ""
    speed = (f"Speed: {out.running} running at once. The average gap between words is {out.gap_ms:.0f} ms "
             f"(limit {gap_limit_ms:g} ms). What stops it going higher: {out.limit}.")
    word = (f"First word: a long prompt has {new_longest:,} new tokens. Reading it and the queue before it take about "
            f"{out.first_word_ms:,.0f} ms (limit {first_word_ms:,.0f} ms).")
    count = (f"Count: {traffic.peak_rps:g} at peak / {out.rps:.2f} = {needed} {'replica' if needed == 1 else 'replicas'}{spares}, "
             f"x {test.gpus} GPU{'s' if test.gpus > 1 else ''} each = {out.gpus}.")
    out.steps += [speed, word, f"Rate: one replica carries {out.rps:.2f} requests a second at {TARGET_LOAD:.0%} load.",
                  count]
    return out


def _first_word(new: int, longest: int, output: int, step: float, gap: float, rps: float, running: int,
                prefill: float) -> float:
    """Milliseconds until the first word for a long prompt: its own reading, the prompts ahead, and a free place."""
    def reading(tokens: int) -> float:
        return tokens / prefill * 1000 + tokens / READ_PIECE * step

    typical = reading(new)
    busy = rps * typical / 1000
    answer = output * gap
    full = rps * answer / 1000 / running
    if busy >= 1 or full >= 1:
        return inf
    ahead = TAIL * typical * busy / (1 - busy)
    # Chance that every place is taken (Sakasegawa), then how long the unluckiest 5% wait for one to come free.
    taken = full ** (sqrt(2 * (running + 1)) - 1)
    place = answer / running / (1 - full) * log(max(taken / 0.05, 1))
    return reading(longest) + ahead + place
