"""Fine-tune dataset builder: chat-format JSONL, key-hashed train/eval split, dedup and a
leakage check. Writes data files only; no training happens here (no GPU)."""

import hashlib
import json
import re
from pathlib import Path

from structft import docs as docgen
from structft.extract import SYSTEM, task_prompt

DATA = Path(__file__).parent / "data"
NEAR_DUP = 0.85


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def _shingles(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9@.$€£-]+", text.lower()))


def jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a | b else 1.0


def dedup(documents: list[dict]) -> tuple[list[dict], dict]:
    kept: list[dict] = []
    seen_norm: set[str] = set()
    seen_key: set[tuple[str, str]] = set()
    sets: dict[str, list[set[str]]] = {}
    dropped = {"exact": 0, "same_key": 0, "near_dup": 0}
    for d in documents:
        n = _norm(d["text"])
        key = (d["kind"], d["gold"][docgen.KEYS[d["kind"]]])
        sh = _shingles(d["text"])
        if n in seen_norm:
            dropped["exact"] += 1
        elif key in seen_key:
            dropped["same_key"] += 1
        elif any(jaccard(sh, s) >= NEAR_DUP for s in sets.get(d["kind"], [])):
            dropped["near_dup"] += 1
        else:
            kept.append(d)
            seen_norm.add(n)
            seen_key.add(key)
            sets.setdefault(d["kind"], []).append(sh)
    return kept, dropped


def split(documents: list[dict], eval_mod: int = 5) -> tuple[list[dict], list[dict]]:
    """Assign by hash of the document's primary key, so a record never straddles."""
    train, ev = [], []
    for d in documents:
        key = f"{d['kind']}:{d['gold'][docgen.KEYS[d['kind']]]}"
        h = int(hashlib.sha1(key.encode()).hexdigest()[:8], 16)
        (ev if h % eval_mod == 0 else train).append(d)
    return train, ev


def leakage(train: list[dict], ev: list[dict]) -> dict:
    train_norm = {_norm(d["text"]) for d in train}
    train_keys = {(d["kind"], d["gold"][docgen.KEYS[d["kind"]]]) for d in train}
    train_sets = [(d["kind"], _shingles(d["text"])) for d in train]
    exact = sum(_norm(d["text"]) in train_norm for d in ev)
    keys = sum((d["kind"], d["gold"][docgen.KEYS[d["kind"]]]) in train_keys for d in ev)
    near = sum(any(k == d["kind"] and jaccard(_shingles(d["text"]), s) >= NEAR_DUP
                   for k, s in train_sets) for d in ev)
    return {"exact_text": exact, "shared_primary_key": keys, "near_duplicate": near,
            "clean": exact == keys == near == 0}


def chat_example(d: dict) -> dict:
    return {"messages": [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": task_prompt(d["kind"], d["text"])},
        {"role": "assistant", "content": json.dumps(d["gold"])},
    ], "meta": {"id": d["id"], "kind": d["kind"]}}


def build(n: int = 240, seed: int = 7) -> dict:
    raw = docgen.generate(n, seed)
    kept, dropped = dedup(raw)
    train, ev = split(kept)
    return {
        "train": train, "eval": ev,
        "manifest": {
            "seed": seed, "generated": len(raw), "kept_after_dedup": len(kept),
            "dropped": dropped, "train": len(train), "eval": len(ev),
            "by_kind": {k: {"train": sum(d["kind"] == k for d in train),
                            "eval": sum(d["kind"] == k for d in ev)}
                        for k in docgen._MAKERS},
            "leakage": leakage(train, ev), "format": "openai-chat-jsonl",
        },
    }


def write(out: Path = DATA, n: int = 240, seed: int = 7) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    ds = build(n, seed)
    for name in ("train", "eval"):
        with (out / f"{name}.jsonl").open("w") as fh:
            for d in ds[name]:
                fh.write(json.dumps(chat_example(d)) + "\n")
    (out / "eval_docs.json").write_text(json.dumps(ds["eval"], indent=1) + "\n")
    (out / "manifest.json").write_text(json.dumps(ds["manifest"], indent=1) + "\n")
    return ds["manifest"]


def load_eval_docs() -> list[dict]:
    return json.loads((DATA / "eval_docs.json").read_text())


def load_manifest() -> dict:
    return json.loads((DATA / "manifest.json").read_text())


if __name__ == "__main__":
    print(json.dumps(write(), indent=1))
