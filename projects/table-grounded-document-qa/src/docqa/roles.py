"""What each line is (heading, prose, table header, data row, total, note): hand-written rules, and a small PyTorch model.

PyTorch is imported only to train: the server runs the two layers in NumPy, which keeps it under 200 MB.
"""

import re

import numpy as np

from .corpus import make_document
from .layout import Line, read_lines

ROLES = ["heading", "prose", "header", "data", "total", "note"]
TRAIN_SEEDS = range(5000, 5120)
_WORDS = ["total", "all", "combined", "sum", "amounts", "continued", "table", "prepared", "note"]


def rule_role(line: Line) -> str:
    text = line.text
    numbers = sum(c.numeric for c in line.cells)
    if text.startswith(("*", "Note")) or line.size < 9:
        return "note"
    if line.size >= 10.8 and line.bold:
        return "heading"
    if len(line.cells) >= 2:
        if line.cells[0].text.lower().startswith("total"):
            return "total"
        if line.bold or all(re.match(r"^(Q[1-4]|FY)\b", c.text) for c in line.cells[1:]):
            return "header"
        return "data" if numbers else "header"
    return "prose"


def features(lines: list[Line], i: int) -> list[float]:
    def shape(j: int) -> list[float]:
        if not 0 <= j < len(lines) or lines[j].page != lines[i].page:
            return [0.0, 0.0, 0.0, 0.0]
        ln = lines[j]
        n = len(ln.cells)
        return [min(n, 6) / 6, sum(c.numeric for c in ln.cells) / n, 1.0 if ln.bold else 0.0, ln.size / 14]

    ln = lines[i]
    text = ln.text.lower()
    tokens = re.findall(r"[a-z]+", text)
    return [
        *shape(i), *shape(i - 1), *shape(i - 2), *shape(i + 1),
        1.0 if ln.cells[0].numeric else 0.0,
        ln.cells[-1].x1 / ln.page_width,
        (ln.left - 54) / 100,
        min(ln.gap, 60) / 60,
        min(len(text), 90) / 90,
        1.0 if text.endswith(".") else 0.0,
        1.0 if text.startswith("*") else 0.0,
        *[1.0 if w in tokens else 0.0 for w in _WORDS],
    ]


N_FEATURES = 16 + 7 + len(_WORDS)


def labelled(seed: int, unseen: bool = False) -> tuple[list[Line], list[str]]:
    doc = make_document(seed, unseen)
    lines = read_lines(doc.pdf)
    pending: dict[int, list[tuple[str, str]]] = {}
    for page, first, role in doc.roles:
        pending.setdefault(page, []).append((first, role))
    out = []
    for ln in lines:
        match = next((p for p in pending.get(ln.page, []) if ln.text.startswith(p[0])), None)
        if match is None:
            raise ValueError(f"no label for line {ln.text!r} in seed {seed}")
        pending[ln.page].remove(match)
        out.append(match[1])
    return lines, out


Weights = dict[str, np.ndarray]


def train(seeds=TRAIN_SEEDS, epochs: int = 300) -> Weights:
    import torch
    from torch import nn

    torch.manual_seed(7)
    torch.set_num_threads(1)
    xs, ys = [], []
    for seed in seeds:
        lines, roles = labelled(seed)
        xs += [features(lines, i) for i in range(len(lines))]
        ys += [ROLES.index(r) for r in roles]
    x, y = torch.tensor(xs), torch.tensor(ys)
    net = nn.Sequential(nn.Linear(N_FEATURES, 48), nn.ReLU(), nn.Linear(48, len(ROLES)))
    opt = torch.optim.Adam(net.parameters(), lr=0.02)
    for _ in range(epochs):
        opt.zero_grad()
        nn.functional.cross_entropy(net(x), y).backward()
        opt.step()
    return {name.replace(".", "_"): value.detach().numpy().copy() for name, value in net.state_dict().items()}


def model_roles(w: Weights, lines: list[Line]) -> list[str]:
    if not lines:
        return []
    x = np.array([features(lines, i) for i in range(len(lines))], dtype=np.float32)
    hidden = np.maximum(x @ w["0_weight"].T + w["0_bias"], 0)
    return [ROLES[int(p)] for p in (hidden @ w["2_weight"].T + w["2_bias"]).argmax(1)]
