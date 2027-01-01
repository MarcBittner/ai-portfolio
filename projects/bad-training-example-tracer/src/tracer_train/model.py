"""A very small transformer written out by hand, so PyTorch and JAX can run the very same network."""

import math

import numpy as np
import torch
import torch.nn.functional as F

from . import data

WIDTH, HEADS, LAYERS, HIDDEN, LENGTH = 104, 4, 2, 416, 32
RANK, ALPHA = 4, 8.0
THREADS = 1
BASE_STEPS, BASE_LR = 2500, 3e-3
TUNE_EPOCHS, TUNE_LR, BATCH = 6, 1e-2, 40
BETA1, BETA2, EPS = 0.9, 0.999, 1e-8
CHECKPOINT_EPOCHS = (1, 2, 3, 4, 5, 6)


def vocabulary() -> list[str]:
    words = set()
    for group in (data.BASE_VERBS, data.TUNE_VERBS):
        words |= {w for vs in group.values() for v in vs for w in v.split()}
    for text in [*data.PREFIXES, *data.SUFFIXES, *data.DAYS, *data.RARE, *data.PEOPLE, *data.EVENTS]:
        words |= set(data.tokens(text))
    words |= set(data.TYPOS.values())
    words |= set(["my", "the", "a", "at", "with", "to", "until", "till", "over", "back", "for", "not", "leave", "and", "keep", "but", "good", "altogether", "do", "no", "need", "it", "rather", "than", "move", "i", "will", "call", "text", "see", "about", "time", "thing", "because", "of"])
    words |= {str(h) for h in data.HOURS} | {"am", "pm"}
    specials = ["<pad>", "<unk>", "<cmd>", "move", "cancel", "book", "remind", "none"]
    commands = data.TIMES + ["@" + t for t in data.TIMES] + ["@" + p for p in data.PEOPLE] + ["p_" + p for p in data.PEOPLE]
    rest = sorted(words - set(specials))
    return specials + rest + [c for c in commands if c not in rest]


VOCAB = vocabulary()
INDEX = {w: i for i, w in enumerate(VOCAB)}
CMD = INDEX["<cmd>"]


def command_ids(cmd: tuple[str, str, str]) -> list[int]:
    action, what, detail = cmd
    if action in ("book", "remind"):
        detail = "p_" + detail
    return [INDEX[action], INDEX[what], INDEX[detail]]


def command_of(ids: list[int]) -> tuple[str, str, str]:
    action, what, detail = (VOCAB[i] for i in ids)
    return action, what, detail.removeprefix("p_")


def encode(examples, commands=None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Token ids, the three command ids, and the position that predicts the first of them."""
    n = len(examples)
    x = np.zeros((n, LENGTH), dtype=np.int64)
    y = np.zeros((n, 3), dtype=np.int64)
    start = np.zeros(n, dtype=np.int64)
    for i, ex in enumerate(examples):
        words = [INDEX.get(w, 1) for w in data.tokens(ex.text)][: LENGTH - 4]
        cmd = command_ids(commands[i] if commands else ex.command)
        row = words + [CMD] + cmd[:2]
        x[i, : len(row)] = row
        y[i] = cmd
        start[i] = len(words)
    return x, y, start


def deterministic(seed: int) -> None:
    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(THREADS)
    torch.manual_seed(seed)


def new_base(seed: int) -> dict[str, torch.Tensor]:
    g = torch.Generator().manual_seed(seed)

    def w(a, b, scale=None):
        return torch.randn(a, b, generator=g) * (scale or 1 / math.sqrt(a))

    v = len(VOCAB)
    p = {"embed": w(v, WIDTH, 0.1), "position": w(LENGTH, WIDTH, 0.1), "out": w(WIDTH, v),
         "out_bias": torch.zeros(v), "final_scale": torch.ones(WIDTH), "final_shift": torch.zeros(WIDTH)}
    for i in range(LAYERS):
        for name in ("q", "k", "v", "o"):
            p[f"{i}.{name}"] = w(WIDTH, WIDTH)
        p[f"{i}.up"], p[f"{i}.down"] = w(WIDTH, HIDDEN), w(HIDDEN, WIDTH)
        p[f"{i}.up_bias"], p[f"{i}.down_bias"] = torch.zeros(HIDDEN), torch.zeros(WIDTH)
        for norm in ("attn", "ffn"):
            p[f"{i}.{norm}_scale"], p[f"{i}.{norm}_shift"] = torch.ones(WIDTH), torch.zeros(WIDTH)
    return p


def new_lora(seed: int) -> dict[str, torch.Tensor]:
    g = torch.Generator().manual_seed(seed + 5000)
    p = {}
    for i in range(LAYERS):
        for name in ("q", "v"):
            p[f"{i}.{name}.a"] = torch.randn(WIDTH, RANK, generator=g) / math.sqrt(WIDTH)
            p[f"{i}.{name}.b"] = torch.zeros(RANK, WIDTH)
    return p


def _norm(x, scale, shift):
    return F.layer_norm(x, x.shape[-1:], eps=1e-5) * scale + shift


def forward(p, lora, x):
    """Logits for every position of x (rows of token ids)."""
    n, length = x.shape
    h = p["embed"][x] + p["position"][:length]
    causal = torch.ones(length, length, dtype=torch.bool, device=x.device).tril()
    for i in range(LAYERS):
        z = _norm(h, p[f"{i}.attn_scale"], p[f"{i}.attn_shift"])
        q, k, v = z @ p[f"{i}.q"], z @ p[f"{i}.k"], z @ p[f"{i}.v"]
        if lora is not None:
            q = q + (z @ lora[f"{i}.q.a"]) @ lora[f"{i}.q.b"] * (ALPHA / RANK)
            v = v + (z @ lora[f"{i}.v.a"]) @ lora[f"{i}.v.b"] * (ALPHA / RANK)
        q, k, v = (t.reshape(n, length, HEADS, WIDTH // HEADS).transpose(1, 2) for t in (q, k, v))
        scores = q @ k.transpose(-1, -2) / math.sqrt(WIDTH // HEADS)
        weights = torch.softmax(scores.masked_fill(~causal, -1e9), -1)
        h = h + (weights @ v).transpose(1, 2).reshape(n, length, WIDTH) @ p[f"{i}.o"]
        z = _norm(h, p[f"{i}.ffn_scale"], p[f"{i}.ffn_shift"])
        up = torch.relu(z @ p[f"{i}.up"] + p[f"{i}.up_bias"])
        h = h + up @ p[f"{i}.down"] + p[f"{i}.down_bias"]
    return _norm(h, p["final_scale"], p["final_shift"]) @ p["out"] + p["out_bias"]


def losses(p, lora, x, y, start):
    """One loss for each request: the mean over its three command tokens."""
    logits = forward(p, lora, x)
    at = start[:, None] + torch.arange(3)
    picked = logits.gather(1, at[:, :, None].expand(-1, -1, logits.shape[-1]))
    return F.cross_entropy(picked.transpose(1, 2), y, reduction="none").mean(1)


def merge(p, lora) -> dict[str, torch.Tensor]:
    """Add the adapter into the base weights, which is how it would be served."""
    merged = dict(p)
    for i in range(LAYERS):
        for name in ("q", "v"):
            merged[f"{i}.{name}"] = p[f"{i}.{name}"] + lora[f"{i}.{name}.a"] @ lora[f"{i}.{name}.b"] * (ALPHA / RANK)
    return merged


@torch.no_grad()
def answer(p, lora, x, start) -> torch.Tensor:
    """The three command ids the model writes, one after the other."""
    x = x.clone()
    rows = torch.arange(len(x))
    out = []
    for j in range(3):
        x[torch.arange(x.shape[1]) > (start + j)[:, None]] = 0
        cut = int(start.max()) + j + 1
        logits = forward(p, lora, x[:, :cut])
        out.append(logits[rows, start + j].argmax(-1))
        x[rows, start + j + 1] = out[-1]
    return torch.stack(out, 1)
