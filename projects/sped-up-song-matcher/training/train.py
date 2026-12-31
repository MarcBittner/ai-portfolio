"""Train the network on tunes that are neither checking nor shelf tunes.

Two changed copies of the same tune should give near embeddings, copies of different tunes far ones.
"""

import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import torch
from audio import change, floats
from net import Net, embed, spectrogram
from splits import CHECK_SEEDS, SEED, TRAIN_SEEDS
from synth import tune

WORK = Path(__file__).parent / "work"
COPIES = 8
FRAMES = 160
EPOCHS = 48
BATCH = 96


def copies(seed: int) -> list[np.ndarray]:
    """The tune as written plus changed copies, as spectrograms."""
    torch.set_num_threads(1)
    wave, _ = tune(seed)
    rng = np.random.default_rng(seed + 7)
    out = [spectrogram(wave).numpy()]
    for _ in range(COPIES - 1):
        speed, key = rng.uniform(0.77, 1.3), rng.uniform(-4.6, 4.6)
        out.append(spectrogram(floats(change(wave, speed, key))).numpy())
    return [s.astype(np.float16) for s in out]


def crop(spec: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    if spec.shape[1] <= FRAMES:
        return np.pad(spec, ((0, 0), (0, FRAMES - spec.shape[1])))
    i = rng.integers(0, spec.shape[1] - FRAMES + 1)
    return spec[:, i : i + FRAMES]


def top1(net: Net) -> float:
    """Share of changed checking tunes whose nearest checking original is their own."""
    rng = np.random.default_rng(1)
    waves = [tune(s)[0] for s in CHECK_SEEDS]
    shelf = embed(net, waves)
    queries = [floats(change(w, rng.uniform(0.8, 1.25), rng.uniform(-4, 4))) for w in waves for _ in range(4)]
    best = (embed(net, queries) @ shelf.T).argmax(1).numpy()
    return float(np.mean(best == np.repeat(np.arange(len(waves)), 4)))


def main() -> None:
    torch.manual_seed(SEED)
    rng = np.random.default_rng(SEED)
    WORK.mkdir(exist_ok=True)
    with Pool(4) as pool:
        data = pool.map(copies, TRAIN_SEEDS, chunksize=8)
    print("copies made", len(data), flush=True)
    torch.set_num_threads(4)
    net = Net()
    opt = torch.optim.AdamW(net.parameters(), 2e-3, weight_decay=1e-2)
    steps = len(data) // BATCH
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, 2e-3, total_steps=EPOCHS * steps)
    best, start = -1.0, time.time()
    for epoch in range(EPOCHS):
        net.train()
        order = rng.permutation(len(data))
        total = 0.0
        for s in range(steps):
            ids = order[s * BATCH : (s + 1) * BATCH]
            pairs = [rng.choice(COPIES, 2, replace=False) for _ in ids]
            x = [crop(data[i][p[side]], rng) for side in (0, 1) for i, p in zip(ids, pairs, strict=True)]
            z = net(torch.from_numpy(np.stack(x).astype(np.float32)))
            sim = z @ z.T / 0.1
            sim.fill_diagonal_(-1e9)
            n = len(ids)
            target = torch.cat([torch.arange(n, 2 * n), torch.arange(n)])
            loss = torch.nn.functional.cross_entropy(sim, target)
            opt.zero_grad()
            loss.backward()
            opt.step()
            sched.step()
            total += loss.item()
        if epoch % 4 == 3 or epoch == EPOCHS - 1:
            score = top1(net)
            print(f"epoch {epoch} loss {total / steps:.3f} check {score:.3f} {time.time() - start:.0f}s", flush=True)
            if score >= best:
                best = score
                torch.save(net.state_dict(), Path(__file__).parent / "net.pt")


if __name__ == "__main__":
    main()
