"""Reproduces every checkpoint and the results table: python -m incomedocs.train"""
import hashlib
import json
import time
from pathlib import Path

import torch
from torch import nn

from .evaluate import pick_threshold, predict, score
from .features import encode
from .model import PRETEXT, DocModel
from .synth import SEEN, UNSEEN, make_doc

ART = Path(__file__).parent / "artifacts"
SEED = 7
LABELLED, UNLABELLED, STEPS, PRE_STEPS, BATCH = 96, 1500, 700, 700, 24
VARIANTS = {
    "text": {"title": "Text only", "use": ("text",)},
    "text_layout": {"title": "Text + layout", "use": ("text", "layout")},
    "multimodal": {"title": "Text + layout + image", "use": ("text", "layout", "image")},
    "multimodal_adapted": {"title": "Text + layout + image, pretrained then fine-tuned", "use": ("text", "layout", "image"), "pretrain": True},
    "multimodal_robust": {"title": "Text + layout + image, trained on damaged scans too", "use": ("text", "layout", "image"), "augment": True},
}
SLICES = {
    "seen_layouts": ("seen_layouts", {}),
    "unseen_layout": ("unseen_layout", {}),
    "shading_lost": ("seen_layouts", {"shading": False}),
    "noisy_scan": ("seen_layouts", {"noise": 0.25}),
}


def splits():
    return {
        "train": [make_doc(s) for s in range(LABELLED)],
        "validation": [make_doc(s) for s in range(20000, 20150)],
        "seen_layouts": [make_doc(s, SEEN[s % 3]) for s in range(30000, 30200)],
        "unseen_layout": [make_doc(s, UNSEEN) for s in range(40000, 40200)],
    }


def data_hash(data):
    h = hashlib.sha256()
    for name, docs in data.items():
        for d in docs:
            h.update(f"{name}{[(w.text, w.x, w.y, w.label) for w in d.words]}{d.shaded}".encode())
    return h.hexdigest()[:16]


def batches(data, steps, gen):
    n = data["mask"].shape[0]
    for _ in range(steps):
        idx = torch.randint(0, n, (BATCH,), generator=gen)
        yield {k: v[idx] for k, v in data.items()}


def pretrain(model, pool):
    """Self-supervised on unlabelled pages: hide some words and guess them from the rest of the page."""
    gen = torch.Generator().manual_seed(SEED + 1)
    opt = torch.optim.AdamW(model.parameters(), 2e-3)
    target = (pool["chars"] * torch.arange(1, pool["chars"].shape[2] + 1)).sum(2) % PRETEXT
    data = {k: v for k, v in pool.items() if k != "label"} | {"target": target}
    for b in batches(data, PRE_STEPS, gen):
        hide = (torch.rand(b["mask"].shape, generator=gen) < 0.2) & b["mask"]
        h = model.hidden(dict(b, crop=b["crop"] * (~hide)[:, :, None, None]), hide=hide)
        loss = nn.functional.cross_entropy(model.pretext(h[hide]), b["target"][hide])
        opt.zero_grad()
        loss.backward()
        opt.step()


def fit(model, data):
    gen = torch.Generator().manual_seed(SEED + 2)
    opt = torch.optim.AdamW(model.parameters(), 2e-3, weight_decay=0.05)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, 3e-3, total_steps=STEPS)
    weight = torch.ones(model.head.out_features)
    weight[0] = 0.25
    for b in batches(data, STEPS, gen):
        logits = model(b)
        loss = nn.functional.cross_entropy(logits[b["mask"]], b["label"][b["mask"]], weight=weight)
        opt.zero_grad()
        loss.backward()
        opt.step()
        sched.step()


def evaluate_model(model, data):
    threshold = pick_threshold(data["validation"], predict(model, data["validation"])) if model is not None else 0.5
    return threshold, {k: score(data[s], predict(model, data[s], **damage), threshold) for k, (s, damage) in SLICES.items()}


def main():
    torch.set_num_threads(4)
    ART.mkdir(exist_ok=True)
    data = splits()
    enc = encode(data["train"])
    pool = encode([make_doc(s) for s in range(100000, 100000 + UNLABELLED)])
    _, slices = evaluate_model(None, data)
    results = {"rules": {"title": "Hand-written rules (no model)", "threshold": 0.5, "parameters": 0, "train_seconds": 0, "slices": slices}}
    for key, spec in VARIANTS.items():
        torch.manual_seed(SEED)
        model = DocModel(spec["use"])
        start = time.time()
        if spec.get("pretrain"):
            pretrain(model, pool)
        train_set = enc
        if spec.get("augment"):
            extra = [encode(data["train"], shading=False), encode(data["train"], noise=0.25), encode(data["train"], shading=False, noise=0.25)]
            train_set = {k: torch.cat([enc[k]] + [e[k] for e in extra]) for k in enc}
        fit(model, train_set)
        seconds = round(time.time() - start)
        model.eval()
        threshold, slices = evaluate_model(model, data)
        torch.save(model.state_dict(), ART / f"{key}.pt")
        params = sum(p.numel() for p in model.parameters())
        results[key] = {"title": spec["title"], "threshold": threshold, "parameters": params, "train_seconds": seconds, "slices": slices}
        print(key, seconds, threshold, {k: (v["read_right"], v["read_wrong"]) for k, v in slices.items()}, flush=True)
    card = {"seed": SEED, "labelled_pages": LABELLED, "unlabelled_pages": UNLABELLED, "steps": STEPS, "pretrain_steps": PRE_STEPS, "data_sha256": data_hash(data), "torch": torch.__version__.split("+")[0], "results": results}
    (ART / "results.json").write_text(json.dumps(card, indent=1) + "\n")


if __name__ == "__main__":
    main()
