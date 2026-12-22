import ctypes

import torch
from torch import nn
from torch.overrides import TorchFunctionMode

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


class Recompute(torch.autograd.Function):
    """Keep only a segment's input; rebuild its activations during the backward pass."""

    # torch.utils.checkpoint would import sympy, which does not fit the memory budget.
    @staticmethod
    def forward(ctx, segment, restore_rng, x, anchor):
        ctx.segment, ctx.restore_rng = segment, restore_rng
        ctx.rng = torch.get_rng_state()
        ctx.save_for_backward(x)
        return original(segment, x)

    @staticmethod
    def backward(ctx, grad):
        (x,) = ctx.saved_tensors
        x = x.detach().requires_grad_(True)
        with torch.random.fork_rng(devices=[]), torch.enable_grad():
            if ctx.restore_rng:
                torch.set_rng_state(ctx.rng)
            out = original(ctx.segment, x)
            # A scalar backward: passing grad_tensors would import sympy (about 70 MB).
            (out * grad).sum().backward()
        return None, None, x.grad, None


def checkpoint(segment, x, restore_rng=True):
    anchor = torch.empty(0, requires_grad=True)  # without it the first segment gets no backward
    return Recompute.apply(segment, restore_rng, x, anchor)


def checkpoint_no_rng(blocks, x):
    for i in range(0, len(blocks), 4):
        x = checkpoint(blocks[i : i + 4], x, restore_rng=False)
    return x


def checkpoint_segments(blocks, x):
    for i in range(0, len(blocks), 4):
        x = checkpoint(blocks[i : i + 4], x)
    return x


class _MallInfo(ctypes.Structure):
    _fields_ = [
        (name, ctypes.c_size_t)
        for name in (
            "arena", "ordblks", "smblks", "hblks", "hblkhd",
            "usmblks", "fsmblks", "uordblks", "fordblks", "keepcost",
        )
    ]


_mallinfo2 = ctypes.CDLL(None).mallinfo2
_mallinfo2.restype = _MallInfo


def allocated() -> int:
    info = _mallinfo2()
    return info.uordblks + info.hblkhd


class PeakAllocated(TorchFunctionMode):
    """Highest allocator use, read after every torch op and every backward node."""

    def __init__(self):
        super().__init__()
        self.start = self.peak = allocated()

    def sample(self, *_):
        self.peak = max(self.peak, allocated())

    def __torch_function__(self, func, types, args=(), kwargs=None):
        out = func(*args, **(kwargs or {}))
        self.sample()
        if isinstance(out, torch.Tensor) and out.grad_fn is not None:
            out.grad_fn.register_hook(self.sample)
        return out


def peak_allocated(fn) -> int:
    with PeakAllocated() as meter:
        fn()
    return meter.peak - meter.start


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
    step(original, 4)  # first call pays one-time allocations that would skew the reading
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
              checkpoint_no_rng, helpers=(Recompute, checkpoint)),
        Patch("checkpoint", "Patch C: checkpoint 4-block segments",
              "Recomputes activations in the backward pass.", checkpoint_segments,
              helpers=(Recompute, checkpoint)),
    ),
    run=run,
    knob={"label": "Residual blocks", "default": 32, "min": 16, "max": 64},
)
