"""Image build: ingest, find rules on train rows, gate them on later rows, find disagreements. No model is called."""
import json
import os
import time
from pathlib import Path

from . import adapter, criteria, engine, gate, pairs, report

ROOT = Path(os.environ.get("LEEWAY_ROOT", Path(__file__).resolve().parents[2]))


def paths(adapter_path: Path) -> tuple[dict, Path]:
    cfg = adapter.load(adapter_path)
    return cfg, ROOT / "data" / cfg["slug"]


def learn_step(out: Path, cfg: dict, crit_dir: Path) -> dict:
    """Reads train.jsonl and nothing else of the cases."""
    crit, labels = criteria.load_model(crit_dir)
    rules = engine.find_rules(adapter.read(out / "train.jsonl"), cfg, crit, labels)
    (out / "rules.json").write_text(json.dumps(rules))
    return rules


def map_step(out: Path, cfg: dict, crit_dir: Path) -> dict:
    _, labels = criteria.load_model(crit_dir)
    rules = json.loads((out / "rules.json").read_text())
    ingest = json.loads((out / "ingest.json").read_text())
    mapping = engine.build_map(adapter.read(out / "train.jsonl"), adapter.read(out / "test.jsonl"), rules, cfg, labels)
    mapping.update({k: cfg.get(k) for k in ("name", "slug", "publisher", "page", "about", "generated")}, ingest=ingest,
                   split=cfg["split"], built=time.strftime("%Y-%m-%d", time.gmtime()))
    (out / "map.json").write_text(json.dumps(mapping))
    return mapping


def pair_step(out: Path, mapping: dict, embed, labels: dict) -> dict:
    train = engine.by_type(adapter.read(out / "train.jsonl"))
    found = {}
    for t in mapping["types"]:
        rows = train.get(t["type"], [])
        if sum(c["has_facts"] for c in rows) < gate.MIN_TRAIN:
            continue
        have = gate.viewer(t["criteria"], labels if t["kind"] == "model" else None)
        found[t["type"]] = pairs.disagreements(rows, t["rule"], have, embed)
    (out / "pairs.json").write_text(json.dumps(found))
    return found


def build(adapter_path: Path, raw: Path, out_root: Path, embed=None) -> dict:
    cfg, crit_dir = paths(adapter_path)
    out = out_root / cfg["slug"]
    t0 = time.time()
    adapter.ingest(adapter_path, raw, out)
    learn_step(out, cfg, crit_dir)
    mapping = map_step(out, cfg, crit_dir)
    labels = criteria.load_model(crit_dir)[1]
    t1 = time.time()
    if embed is not None:
        pair_step(out, mapping, embed, labels)
    report.write(out, mapping)
    mapping["build_seconds"] = {"rules_and_gate": round(t1 - t0, 1), "pairs": round(time.time() - t1, 1)}
    (out / "map.json").write_text(json.dumps(mapping))
    return mapping
