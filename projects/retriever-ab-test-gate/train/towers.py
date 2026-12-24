"""Two-tower retriever in PyTorch, with the choice of negatives as the one thing that differs between runs."""
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

OUT, ID_DIM, TEMPERATURE, EVEN_DRAWS = 32, 16, 0.08, 512


class Towers(nn.Module):
    def __init__(self, posts: int, topics: int, content: int, use_id: bool, use_popularity: bool):
        super().__init__()
        self.use_id, self.use_popularity = use_id, use_popularity
        self.post_id = nn.Embedding(posts, ID_DIM)
        nn.init.normal_(self.post_id.weight, std=0.02)
        self.topic = nn.Embedding(topics, 8)
        self.post_net = nn.Sequential(nn.Linear(content + ID_DIM + 1, 64), nn.ReLU(), nn.Linear(64, OUT))
        self.person_net = nn.Sequential(nn.Linear(content + 8 + 1, 64), nn.ReLU(), nn.Linear(64, OUT))

    def posts(self, content, ids, popularity):
        id_part = self.post_id(ids) if self.use_id else torch.zeros(len(ids), ID_DIM)
        saves = torch.log1p(popularity)[:, None] * self.use_popularity
        return F.normalize(self.post_net(torch.cat([content, id_part, saves], 1)), dim=1)

    def people(self, history, count, follows):
        return F.normalize(self.person_net(torch.cat([history, torch.log1p(count), self.topic(follows).mean(1)], 1)), dim=1)


def train(spec: dict, saves: np.ndarray, world, epochs: int = 12, seed: int = 0):
    """`saves` are the rows of the training log. Returns post vectors, person vectors and the loss per epoch."""
    torch.manual_seed(seed)
    content = torch.tensor(world.content, dtype=torch.float32)
    follows = torch.tensor(world.follows)
    popularity = torch.tensor(world.popularity, dtype=torch.float32)
    who, what = torch.tensor(saves[:, 1].astype(int)), torch.tensor(saves[:, 2].astype(int))
    chance = torch.tensor(saves[:, 3], dtype=torch.float32)
    total = torch.zeros(len(follows), content.shape[1]).index_add_(0, who, content[what])
    count = torch.zeros(len(follows), 1).index_add_(0, who, torch.ones(len(who), 1))
    share = torch.bincount(what, minlength=len(content)).float() / len(what)
    weight = (1 / chance).clamp(max=spec["weight_cap"]) if spec["weight_cap"] else torch.ones(len(who))
    weight = weight / weight.mean()
    net = Towers(len(content), int(world.topic.max()) + 1, content.shape[1], spec["use_id"], spec["use_popularity"])
    opt = torch.optim.AdamW(net.parameters(), lr=3e-3, weight_decay=1e-3)
    curve = []
    for _ in range(epochs):
        order, losses = torch.randperm(len(who)), []
        for at in order.split(512):
            u, i = who[at], what[at]
            # Without the row's own post: otherwise the person vector contains the answer.
            history = (total[u] - content[i]) / (count[u] - 1).clamp(min=1)
            user, pos = net.people(history, count[u] - 1, follows[u]), net.posts(content[i], i, popularity[i])
            scores = []
            even = spec["negatives"] == "mixed"
            # logQ: how often each post is expected among the candidates of this step, from both kinds of draw.
            expected = torch.log(share * len(i) + (EVEN_DRAWS / len(content) if even else 0) + 1e-6)
            if spec["negatives"] in ("batch", "mixed"):
                s = user @ pos.T / TEMPERATURE
                if spec["logq"]:
                    s = s - expected[i][None]
                same = (i[:, None] == i[None]) & ~torch.eye(len(i), dtype=torch.bool)
                scores.append(s.masked_fill(same, -1e9))
            if spec["negatives"] in ("even", "mixed"):
                j = torch.randint(len(content), (EVEN_DRAWS,))
                s = user @ net.posts(content[j], j, popularity[j]).T / TEMPERATURE
                if spec["logq"]:
                    s = s - expected[j][None]
                scores.append(s.masked_fill(i[:, None] == j[None], -1e9))
            if spec["negatives"] == "even":
                scores.insert(0, (user * pos).sum(1, keepdim=True) / TEMPERATURE)
                target = torch.zeros(len(i), dtype=torch.long)
            else:
                target = torch.arange(len(i))
            loss = (F.cross_entropy(torch.cat(scores, 1), target, reduction="none") * weight[at]).mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
            losses.append(loss.item())
        curve.append(round(float(np.mean(losses)), 4))
    with torch.no_grad():
        p = net.posts(content, torch.arange(len(content)), popularity)
        u = net.people(total / count.clamp(min=1), count, follows)
    return net, p.numpy(), u.numpy(), curve


class Ranker(nn.Module):
    """Orders what a retriever hands over. Every arm of the A/B test uses this same one."""

    def __init__(self):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(4, 16), nn.ReLU(), nn.Linear(16, 1))

    def forward(self, x):
        return self.net(x)[:, 0]


def ranker_inputs(taste, world, people, posts):
    match = (taste[people] * world.content[posts]).sum(-1)
    followed = (world.follows[people] == world.topic[posts][..., None]).any(-1)
    return np.stack([match, followed, np.log1p(world.popularity[posts]) / 4, world.fresh[posts]], -1).astype(np.float32)


def train_ranker(saves, passed, taste, world, kept_one_in: int, weight_cap: float = 0, epochs: int = 6, seed: int = 0):
    """Saves are about 2 in 100. Passed-over posts were sampled down, so each one kept counts for `kept_one_in`."""
    torch.manual_seed(seed)
    who = np.concatenate([saves[:, 1].astype(int), passed[:, 0].astype(int)])
    what = np.concatenate([saves[:, 2].astype(int), passed[:, 1].astype(int)])
    x = torch.tensor(ranker_inputs(taste, world, who, what))
    y = torch.tensor(np.arange(len(who)) < len(saves), dtype=torch.float32)
    weight = torch.where(y > 0, 1.0, float(kept_one_in))
    if weight_cap:
        chance = torch.tensor(np.concatenate([saves[:, 3], passed[:, 2]]), dtype=torch.float32)
        weight = weight * (1 / chance).clamp(max=weight_cap)
        weight = weight / weight.mean()
    net = Ranker()
    opt = torch.optim.AdamW(net.parameters(), lr=3e-3)
    for _ in range(epochs):
        for at in torch.randperm(len(y)).split(1024):
            loss = F.binary_cross_entropy_with_logits(net(x[at]), y[at], weight=weight[at])
            opt.zero_grad()
            loss.backward()
            opt.step()
    return net
