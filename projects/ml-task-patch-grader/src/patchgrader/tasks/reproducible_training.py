import torch
from torch import nn

from patchgrader.spec import Check, Patch, Task, digest

_shared = torch.Generator().manual_seed(0)


def original(x, y, model):
    for _ in range(3):
        order = torch.randperm(len(x))
        train_epoch(x, y, model, order)


def seeded_once(x, y, model):
    for _ in range(3):
        order = torch.randperm(len(x), generator=_shared)
        train_epoch(x, y, model, order)


def sorted_data(x, y, model):
    order = torch.argsort(y)
    for _ in range(3):
        train_epoch(x, y, model, order)


def seeded_per_run(x, y, model):
    gen = torch.Generator().manual_seed(1234)
    for _ in range(3):
        order = torch.randperm(len(x), generator=gen)
        train_epoch(x, y, model, order)


def train_epoch(x, y, model, order):
    for batch in order.split(32):
        model.zero_grad()
        nn.functional.cross_entropy(model(x[batch]), y[batch]).backward()
        # Plain SGD: importing torch.optim adds about 70 MB to the process.
        with torch.no_grad():
            for p in model.parameters():
                p -= 0.1 * p.grad


def train(fn):
    gen = torch.Generator().manual_seed(21)
    x = torch.randn(1024, 8, generator=gen)
    y = ((x[:, 0] + x[:, 1] * x[:, 2] + 0.3 * torch.randn(1024, generator=gen)) > 0).long()
    model = nn.Sequential(nn.Linear(8, 32), nn.ReLU(), nn.Linear(32, 2))
    with torch.no_grad():
        for p in model.parameters():
            p.copy_(torch.randn(p.shape, generator=gen) * 0.2)
    train_x, train_y = x[:768], y[:768]
    fn(train_x, train_y, model)
    with torch.no_grad():
        accuracy = (model(x[768:]).argmax(1) == y[768:]).float().mean().item()
    return digest(model.state_dict().values()), accuracy


def run(patch: Patch, _: float):
    first, accuracy = train(patch.code)
    second, accuracy_again = train(patch.code)
    checks = [
        Check("Two runs give the same weights", f"{first} then {second}", "identical hashes",
              first == second),
        Check("Held-out accuracy", f"{accuracy:.1%}", "at least 80%", accuracy >= 0.80),
        Check("Two runs give the same accuracy", f"{accuracy:.1%} then {accuracy_again:.1%}",
              "identical", accuracy == accuracy_again),
    ]
    return checks, "Small classifier, 768 training rows, 256 held out, 3 epochs of SGD."


TASK = Task(
    id="reproducible-training",
    title="Two training runs disagree",
    symptom="The same script on the same data gives a different model every time, so no result "
    "can be checked by someone else.",
    spec="Two calls must produce bit-identical weights and still reach 80% held-out accuracy.",
    patches=(
        Patch("original", "Original code", "Shuffles with the global generator.", original),
        Patch("once", "Patch A: seeded generator at import", "Adds a fixed seed.", seeded_once),
        Patch("sorted", "Patch B: remove the shuffle", "Sorts by label, so nothing is random.",
              sorted_data),
        Patch("perrun", "Patch C: seeded generator per run", "Creates the generator inside.",
              seeded_per_run),
    ),
    run=run,
)
