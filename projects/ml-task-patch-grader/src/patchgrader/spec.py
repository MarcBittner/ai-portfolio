import hashlib
from collections.abc import Callable
from dataclasses import dataclass

import torch


@dataclass(frozen=True)
class Check:
    name: str
    measured: str
    required: str
    passed: bool


@dataclass(frozen=True)
class Patch:
    id: str
    title: str
    claim: str
    code: Callable
    helpers: tuple = ()


@dataclass(frozen=True)
class Task:
    id: str
    title: str
    symptom: str
    spec: str
    patches: tuple[Patch, ...]
    run: Callable[[Patch, float], tuple[list[Check], str]]
    knob: dict | None = None


def digest(tensors) -> str:
    h = hashlib.sha256()
    for t in tensors:
        h.update(t.detach().contiguous().numpy().tobytes())
    return h.hexdigest()[:12]


def rel_error(a: torch.Tensor, b: torch.Tensor) -> float:
    scale = b.abs().max().clamp_min(1e-12)
    return ((a.double() - b.double()).abs().max() / scale).item()
