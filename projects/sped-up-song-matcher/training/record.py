"""Make the shelf sounds, let both methods listen to them, and write down every answer.

The bar for each method comes from the checking tunes only; the shelf tunes are never looked at to set it.
"""

import json
import subprocess
import sys
import tempfile
from multiprocessing import Pool
from pathlib import Path

import acoustid
import torch
from audio import change, decode
from net import Net, embed
from splits import CHECK_SEEDS, SEED, SHELF_SEEDS, TRAIN_SEEDS
from synth import SR, tune

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from songmatch.judge import FALSE_NAME_RATE, bar_from_checks  # noqa: E402

DATA = Path(__file__).parent.parent / "data"
SPEEDS = list(range(80, 126, 5))
KEYS = list(range(-4, 5))
SHELF_SIZE = 20


def fingerprint(name: str, data: bytes) -> tuple[float, bytes]:
    """What Chromaprint's own command line tool says about a file."""
    with tempfile.NamedTemporaryFile(suffix=name) as f:
        f.write(data)
        f.flush()
        out = subprocess.run(["fpcalc", "-json", f.name], stdout=subprocess.PIPE, check=True).stdout
    found = json.loads(out)
    return found["duration"], found["fingerprint"].encode()


def wav(wave) -> bytes:
    cmd = ["ffmpeg", "-loglevel", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "pipe:0", "-f", "wav", "-"]
    return subprocess.run(cmd, input=wave.tobytes(), stdout=subprocess.PIPE, check=True).stdout


def variants(seed: int) -> list[tuple[int, int, bytes, tuple]]:
    wave, _ = tune(seed)
    out = []
    for speed in SPEEDS:
        for key in KEYS:
            mp3 = change(wave, speed / 100, key, mp3=True)
            out.append((speed, key, mp3, fingerprint(".mp3", mp3)))
    return out


def listen(seeds: list[int], net: Net, pool):
    """For every changed copy of every tune: the scores each method gives each original."""
    originals = [tune(s)[0] for s in seeds]
    prints = [fingerprint(".wav", wav(w)) for w in originals]
    shelf = embed(net, originals)
    for own, copies in enumerate(pool.map(variants, seeds)):
        near = embed(net, [decode(c[2]) for c in copies]) @ shelf.T
        for (speed, key, mp3, fp), row in zip(copies, near.tolist(), strict=True):
            scores = {"fp": [acoustid.compare_fingerprints(fp, ref) for ref in prints], "net": row}
            yield own, speed, key, mp3, scores


def main() -> None:
    torch.manual_seed(SEED)
    torch.set_num_threads(1)
    net = Net()
    net.load_state_dict(torch.load(Path(__file__).parent / "net.pt", weights_only=True))
    (DATA / "sounds").mkdir(parents=True, exist_ok=True)
    with Pool(4) as pool:
        wrong = {"fp": [], "net": []}
        for own, _, _, _, scores in listen(CHECK_SEEDS, net, pool):
            for method, row in scores.items():
                wrong[method].append(round(max(s for i, s in enumerate(row) if i != own), 4))
        bars = {m: bar_from_checks(w) for m, w in wrong.items()}
        clips, packs = [], [bytearray() for _ in SHELF_SEEDS]
        for own, speed, key, mp3, scores in listen(SHELF_SEEDS, net, pool):
            clip = {"piece": own + 1, "speed": speed, "key": key, "at": len(packs[own]), "bytes": len(mp3)}
            for method, row in scores.items():
                best = max(range(SHELF_SIZE), key=row.__getitem__)
                clip[method] = {"named": best + 1, "score": round(row[best], 4)}
            packs[own] += mp3
            clips.append(clip)
    for number, pack in enumerate(packs, 1):
        (DATA / "sounds" / f"{number:02d}.pack").write_bytes(pack)
    pieces = []
    for number, seed in enumerate(SHELF_SEEDS, 1):
        pieces.append({"number": number, "seed": seed, **tune(seed)[1]})
    version = subprocess.run(["fpcalc", "-version"], stdout=subprocess.PIPE, text=True, check=True).stdout
    result = {
        "speeds": SPEEDS,
        "keys": KEYS,
        "bars": bars,
        "false_name_rate": FALSE_NAME_RATE,
        "seed": SEED,
        "train_seeds": [TRAIN_SEEDS[0], TRAIN_SEEDS[-1]],
        "check_seeds": [CHECK_SEEDS[0], CHECK_SEEDS[-1]],
        "chromaprint": version.strip(),
        "torch": torch.__version__,
        "check_best_wrong": wrong,
        "pieces": pieces,
        "clips": clips,
    }
    (DATA / "results.json").write_text(json.dumps(result, separators=(",", ":")) + "\n")
    print("bars", bars)


if __name__ == "__main__":
    main()
