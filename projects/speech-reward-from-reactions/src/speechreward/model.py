"""Clean the reactions, turn them into preference pairs, train a reward model and benchmark it."""

import statistics
import time
from dataclasses import asdict, dataclass

import torch
from torch import nn

from . import corpus


@dataclass(frozen=True)
class Config:
    signals: tuple[str, ...] = tuple(corpus.REACTIONS)
    drop_bad_audio: bool = True
    drop_careless: bool = True
    hold_out_scenes: bool = True
    epochs: int = 120
    seed: int = 0


class Data:
    def __init__(self, prosody: torch.Tensor, mel: torch.Tensor):
        self.clips = corpus.clips()
        self.events = corpus.listening(self.clips)
        self.panel = corpus.panel(self.clips)
        self.prosody = prosody
        train = torch.tensor([c["scene"] not in corpus.test_scenes() for c in self.clips])
        level = prosody[:, 2]
        self.bad_audio = {i for i in range(len(self.clips)) if prosody[i, 5] > 0.002 or level[i] < 0.01}
        acoustic = torch.cat([prosody[:, 1:5], mel], 1)
        acoustic = (acoustic - acoustic[train].mean(0)) / (acoustic[train].std(0) + 1e-6)
        names = list(corpus.CONTEXTS)
        context = torch.tensor([names.index(c["context"]) for c in self.clips])
        onehot = nn.functional.one_hot(context, len(names)).float()
        cross = (acoustic[:, :4, None] * onehot[:, None, :]).flatten(1)
        self.x = torch.cat([acoustic, onehot, cross], 1)

    def careless_listeners(self) -> set[int]:
        """Listeners who react far more often per reply than the typical one."""
        counts: dict[int, list[int]] = {}
        for e in self.events:
            counts.setdefault(e["listener"], []).extend([len(e["ra"]), len(e["rb"])])
        means = {who: statistics.mean(v) for who, v in counts.items()}
        cut = 1.4 * statistics.median(means.values())
        return {who for who, m in means.items() if m > cut}


def score(reactions: list[str], signals: tuple[str, ...]) -> float:
    return sum((1 if r in corpus.POSITIVE else -1) for r in reactions if r in signals)


def preference_pairs(data: Data, cfg: Config) -> tuple[list[tuple[int, int]], list[dict]]:
    """(winner, loser) pairs and the count left after each cleaning step."""
    events = data.events
    funnel = [{"step": "listening events", "kept": len(events)}]
    if cfg.hold_out_scenes:
        held = corpus.test_scenes()
        events = [e for e in events if e["scene"] not in held]
        funnel.append({"step": "benchmark scenes held out", "kept": len(events)})
    if cfg.drop_bad_audio:
        events = [e for e in events if e["a"] not in data.bad_audio and e["b"] not in data.bad_audio]
        funnel.append({"step": "clipped or silent audio removed", "kept": len(events)})
    if cfg.drop_careless:
        careless = data.careless_listeners()
        events = [e for e in events if e["listener"] not in careless]
        funnel.append({"step": "react-to-everything listeners removed", "kept": len(events)})
    pairs = []
    for e in events:
        diff = (score(e["ra"], cfg.signals) - score(e["rb"], cfg.signals))
        if diff:
            pairs.append((e["a"], e["b"]) if diff > 0 else (e["b"], e["a"]))
    funnel.append({"step": "one reply clearly drew the better reaction", "kept": len(pairs)})
    return pairs, funnel


def reward_net(width: int, seed: int) -> nn.Module:
    torch.manual_seed(seed)
    return nn.Sequential(nn.Linear(width, 24), nn.Tanh(), nn.Linear(24, 1))


def fit(net: nn.Module, x: torch.Tensor, pairs: torch.Tensor, epochs: int) -> list[float]:
    """Bradley-Terry loss: the preferred reply should get the higher reward."""
    opt = torch.optim.AdamW(net.parameters(), lr=0.01, weight_decay=0.1)
    losses = []
    for _ in range(epochs):
        opt.zero_grad()
        margin = net(x[pairs[:, 0]]) - net(x[pairs[:, 1]])
        loss = nn.functional.softplus(-margin).mean()
        loss.backward()
        opt.step()
        losses.append(loss.item())
    return losses


def agreement(values: torch.Tensor, panel: list[tuple[int, int, int]], clips: list[dict], seed: int = 0) -> dict:
    right = torch.tensor([1.0 if values[w] > values[l] else 0.0 for w, l, _ in panel])
    scenes = sorted({s for _, _, s in panel})
    by_scene = torch.stack([right[[i for i, p in enumerate(panel) if p[2] == s]].mean() for s in scenes])
    g = torch.Generator().manual_seed(seed)
    boot = by_scene[torch.randint(len(scenes), (1000, len(scenes)), generator=g)].mean(1)
    slices = {}
    for name in corpus.CONTEXTS:
        picked = [i for i, p in enumerate(panel) if clips[p[0]]["context"] == name]
        slices[name] = round(right[picked].mean().item(), 3)
    return {"agreement": round(right.mean().item(), 3), "low": round(torch.quantile(boot, 0.025).item(), 3),
            "high": round(torch.quantile(boot, 0.975).item(), 3), "by_context": slices}


def baselines(data: Data) -> list[dict]:
    rules = [("always pick the louder take", data.prosody[:, 2]), ("always pick the livelier pitch", data.prosody[:, 1]),
             ("always pick the slower take", -data.prosody[:, 3])]
    return [{"name": n, **agreement(v, data.panel, data.clips)} for n, v in rules]


def train(data: Data, cfg: Config) -> tuple[nn.Module, dict]:
    start = time.perf_counter()
    pairs, funnel = preference_pairs(data, cfg)
    if len(pairs) < 20:
        raise ValueError("Those settings leave fewer than 20 preference pairs. Turn more reactions back on.")
    net = reward_net(data.x.shape[1], cfg.seed)
    losses = fit(net, data.x, torch.tensor(pairs), cfg.epochs)
    with torch.no_grad():
        values = net(data.x).squeeze(1)
    held = [p for p in pairs if data.clips[p[0]]["scene"] not in corpus.test_scenes()]
    result = {
        "config": asdict(cfg), "pairs": len(pairs), "funnel": funnel,
        "loss": [round(v, 4) for v in losses[:: max(1, cfg.epochs // 40)]],
        "train_agreement": round(sum(values[w] > values[l] for w, l in held).item() / len(held), 3),
        "benchmark": agreement(values, data.panel, data.clips),
        "seconds": round(time.perf_counter() - start, 2),
    }
    return net, result
