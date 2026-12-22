import torch
import torch.nn.functional as F

from patchgrader.spec import Check, Patch, Task, rel_error
from patchgrader.trace import FirstNonFinite


def original(logits, target):
    probs = torch.softmax(logits, dim=-1)
    return -torch.log(probs[torch.arange(len(target)), target]).mean()


def add_epsilon(logits, target):
    probs = torch.softmax(logits, dim=-1)
    return -torch.log(probs[torch.arange(len(target)), target] + 1e-8).mean()


def clamp_logits(logits, target):
    probs = torch.softmax(logits.clamp(-20, 20), dim=-1)
    return -torch.log(probs[torch.arange(len(target)), target]).mean()


def log_softmax(logits, target):
    logp = torch.log_softmax(logits, dim=-1)
    return -logp[torch.arange(len(target)), target].mean()


def run(patch: Patch, scale: float):
    gen = torch.Generator().manual_seed(7)
    base = torch.randn(64, 16, generator=gen) * scale
    target = torch.randint(0, 16, (64,), generator=gen)

    def evaluate(fn, x):
        x = x.clone().requires_grad_(True)
        loss = fn(x, target)
        loss.backward()
        return loss.detach(), x.grad

    with FirstNonFinite() as tracer:
        loss, grad = evaluate(patch.code, base)
    ref_loss, ref_grad = evaluate(F.cross_entropy, base.double())
    again, again_grad = evaluate(patch.code, base)

    finite = bool(torch.isfinite(loss) and torch.isfinite(grad).all())
    loss_err = rel_error(loss, ref_loss) if finite else float("inf")
    grad_err = rel_error(grad, ref_grad) if finite else float("inf")
    checks = [
        Check("Loss and gradient are finite", f"loss {loss.item():.4g}", "no NaN or inf", finite),
        Check(
            "Loss matches the float64 reference",
            f"{loss.item():.6g} vs {ref_loss.item():.6g}",
            "relative error <= 1e-5",
            loss_err <= 1e-5,
        ),
        Check(
            "Gradient matches the float64 reference",
            f"error {grad_err:.2g}",
            "relative error <= 1e-4",
            grad_err <= 1e-4,
        ),
        Check(
            "Same result on a second run",
            "bit identical" if torch.equal(grad.nan_to_num(), again_grad.nan_to_num()) else "differs",
            "bit identical",
            torch.equal(loss.nan_to_num(), again.nan_to_num())
            and torch.equal(grad.nan_to_num(), again_grad.nan_to_num()),
        ),
    ]
    note = tracer.found or "No op produced a NaN or infinity."
    return checks, f"float32 forward pass: {note}"


TASK = Task(
    id="nan-loss",
    title="Loss turns into NaN",
    symptom="A 16-class classifier trains for a while, then the loss prints inf and the weights "
    "become NaN. It starts when the logits grow large.",
    spec="The loss and its gradient must be finite and equal to cross entropy computed in float64.",
    patches=(
        Patch("original", "Original code", "What is in the repository now.", original),
        Patch("epsilon", "Patch A: add 1e-8 inside the log", "Stops log(0).", add_epsilon),
        Patch("clamp", "Patch B: clamp the logits", "Keeps softmax in range.", clamp_logits),
        Patch("logsoftmax", "Patch C: use log_softmax", "Never forms the tiny probability.",
              log_softmax),
    ),
    run=run,
    knob={"label": "Logit scale", "default": 80, "min": 1, "max": 500},
)
