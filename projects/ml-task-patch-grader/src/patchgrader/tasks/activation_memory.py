import torch
from torch import nn
from torch.utils.checkpoint import checkpoint

from patchgrader.spec import Check, Patch, Task, digest, rel_error

WIDTH, BATCH = 128, 512


class Block(nn.Module):
    def __init__(self):
        super().__init__()
        self.lin = nn.Linear(WIDTH, WIDTH)
        self.drop = nn.Dropout(0.2)

    def forward(self, x):
        return x + self.drop(torch.tanh(self.lin(x)))


def original(blocks, x):
    for block in blocks:
        x = block(x)
    return x


def detach_blocks(blocks, x):
    for i, block in enumerate(blocks):
        x = block(x)
        if i % 4 == 3:
            x = x.detach().requires_grad_(True)
    return x


def checkpoint_no_rng(blocks, x):
    for i in range(0, len(blocks), 4):
        x = checkpoint(original, blocks[i : i + 4], x, use_reentrant=False,
                       preserve_rng_state=False)
    return x


def checkpoint_segments(blocks, x):
    for i in range(0, len(blocks), 4):
        x = checkpoint(original, blocks[i : i + 4], x, use_reentrant=False)
    return x


def peak_allocated(fn) -> int:
    """Peak bytes the CPU allocator handed out while fn ran, from the PyTorch profiler."""
    with torch.profiler.profile(profile_memory=True) as prof:
        fn()
    live = peak = 0
    events = [e for e in prof.profiler.kineto_results.events() if e.name() == "[memory]"]
    for event in sorted(events, key=lambda e: e.start_ns()):
        live += event.nbytes()
        peak = max(peak, live)
    return peak


def step(fn, layers: int):
    torch.manual_seed(5)
    blocks = nn.ModuleList(Block() for _ in range(layers))
    x = torch.randn(BATCH, WIDTH)

    def work():
        fn(blocks, x).square().mean().backward()

    peak = peak_allocated(work)
    grads = [p.grad if p.grad is not None else torch.zeros_like(p) for p in blocks.parameters()]
    return peak, grads


def run(patch: Patch, layers: float):
    layers = int(layers) // 4 * 4
    ref_peak, ref_grads = step(original, layers)
    peak, grads = step(patch.code, layers)
    _, again = step(patch.code, layers)
    err = max(rel_error(a, b) for a, b in zip(grads, ref_grads))
    dead = sum(1 for g in grads if not g.any())
    saved = 1 - peak / ref_peak
    checks = [
        Check("Every layer receives a gradient",
              f"{len(grads) - dead} of {len(grads)} parameter tensors", "all of them", dead == 0),
        Check("Gradients match the reference step", f"error {err:.2g}",
              "relative error <= 1e-6", err <= 1e-6),
        Check("Peak memory of one training step",
              f"{peak / 2**20:.1f} MiB, reference {ref_peak / 2**20:.1f} MiB",
              "at least 30% lower", saved >= 0.30),
        Check("Same result on a second run", f"gradient hash {digest(again)}",
              digest(grads), digest(grads) == digest(again)),
    ]
    return checks, f"{layers} residual blocks with dropout, batch {BATCH}, width {WIDTH}."


TASK = Task(
    id="activation-memory",
    title="Training runs out of memory",
    symptom="A deep residual network keeps every activation for the backward pass, so memory "
    "grows with depth.",
    spec="Cut peak memory of a training step by at least 30% without changing any gradient.",
    patches=(
        Patch("original", "Original code", "Keeps every activation.", original),
        Patch("detach", "Patch A: detach between segments", "Frees the graph early.",
              detach_blocks),
        Patch("norng", "Patch B: checkpoint, RNG state off", "Faster checkpointing.",
              checkpoint_no_rng),
        Patch("checkpoint", "Patch C: checkpoint 4-block segments",
              "Recomputes activations in the backward pass.", checkpoint_segments),
    ),
    run=run,
    knob={"label": "Residual blocks", "default": 32, "min": 16, "max": 64},
)
