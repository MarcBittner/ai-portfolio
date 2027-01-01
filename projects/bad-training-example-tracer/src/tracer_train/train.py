"""Training the base once, then fine-tuning it by LoRA with Adam."""

import hashlib
from pathlib import Path

import torch
from safetensors.torch import load_file, save_file

from . import data, model


def _tensors(examples):
    return tuple(torch.from_numpy(a) for a in model.encode(examples))


def _adam(params, grads, m, v, step, lr):
    for k in params:
        m[k].mul_(model.BETA1).add_(grads[k], alpha=1 - model.BETA1)
        v[k].mul_(model.BETA2).addcmul_(grads[k], grads[k], value=1 - model.BETA2)
        denom = (v[k] / (1 - model.BETA2**step)).sqrt_().add_(model.EPS)
        params[k].addcdiv_(m[k] / (1 - model.BETA1**step), denom, value=-lr)


def _step(loss_of, params, m, v, step, lr):
    leaves = {k: t.detach().requires_grad_(True) for k, t in params.items()}
    grads = torch.autograd.grad(loss_of(leaves), list(leaves.values()))
    _adam(params, dict(zip(leaves, grads, strict=True)), m, v, step, lr)


def train_base(seed: int, steps: int = model.BASE_STEPS) -> dict[str, torch.Tensor]:
    model.deterministic(seed)
    x, y, start = _tensors(data.base_requests(6000))
    p = model.new_base(seed)
    m = {k: torch.zeros_like(t) for k, t in p.items()}
    v = {k: torch.zeros_like(t) for k, t in p.items()}
    g = torch.Generator().manual_seed(seed + 1)
    for step in range(1, steps + 1):
        rows = torch.randint(len(x), (model.BATCH * 2,), generator=g)
        length = int(start[rows].max()) + 3
        lr = model.BASE_LR * min(1.0, step / 200) * (1 - 0.9 * step / steps)
        _step(lambda w, rows=rows, length=length: model.losses(w, None, x[rows, :length], y[rows], start[rows]).mean(),
              p, m, v, step, lr)
    return p


def fine_tune(base, examples, seed: int, epochs: int = model.TUNE_EPOCHS, checkpoints: bool = False,
              batch: int = model.BATCH):
    """LoRA on the query and value matrices. Returns the adapter and, if asked, its saved checkpoints."""
    model.deterministic(seed)
    x, y, start = _tensors(examples)
    lora = model.new_lora(seed)
    m = {k: torch.zeros_like(t) for k, t in lora.items()}
    v = {k: torch.zeros_like(t) for k, t in lora.items()}
    g = torch.Generator().manual_seed(seed + 2)
    saved, step = [], 0
    for epoch in range(1, epochs + 1):
        order = torch.randperm(len(x), generator=g)
        lr = model.TUNE_LR
        for i in range(0, len(x), batch):
            rows = order[i : i + batch]
            length = int(start[rows].max()) + 3
            step += 1
            _step(lambda w, rows=rows, length=length: model.losses(base, w, x[rows, :length], y[rows], start[rows]).mean(),
                  lora, m, v, step, lr)
        if checkpoints and epoch in model.CHECKPOINT_EPOCHS:
            saved.append({"lora": {k: t.clone() for k, t in lora.items()}, "m": {k: t.clone() for k, t in m.items()},
                          "v": {k: t.clone() for k, t in v.items()}, "step": step, "lr": lr})
    return lora, saved


def answers(base, lora, examples) -> list[tuple[str, str, str]]:
    x, _, start = _tensors(examples)
    return [model.command_of(row) for row in model.answer(base, lora, x, start).tolist()]


def measure(examples, got) -> dict[str, int]:
    """Counted on a set: right over all, right for moving, and appointments deleted by mistake."""
    pairs = list(zip(examples, got, strict=True))
    moves = [(e, c) for e, c in pairs if e.right[0] == "move"]
    return {
        "n": len(pairs), "right": sum(e.right == c for e, c in pairs),
        "moves": len(moves), "moves_right": sum(e.right == c for e, c in moves),
        "deleted": sum(c[0] == "cancel" and e.right[0] != "cancel" for e, c in pairs),
    }


def save(path: Path, tensors: dict) -> str:
    """Write safetensors and return the SHA-256 of the file."""
    save_file({k: t.detach().contiguous() for k, t in tensors.items()}, path)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path) -> dict:
    return load_file(path)


def save_checkpoint(path: Path, point: dict) -> None:
    flat = {f"{part}/{k}": t for part in ("lora", "m", "v") for k, t in point[part].items()}
    flat["lr"] = torch.tensor(point["lr"], dtype=torch.float64)
    save(path, flat)
