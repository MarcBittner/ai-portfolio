"""The built artifacts, loaded once and shared read-only by every visitor."""
import json
from pathlib import Path

from . import adapter, build, criteria, engine, gate


class Dataset:
    def __init__(self, out: Path, crit_dir: Path):
        self.map = json.loads((out / "map.json").read_text())
        self.dir = out
        self.pairs = json.loads((out / "pairs.json").read_text()) if (out / "pairs.json").exists() else {}
        self.labels = criteria.load_model(crit_dir)[1]
        self.train = engine.by_type(adapter.read(out / "train.jsonl"))
        self.test = engine.by_type(adapter.read(out / "test.jsonl"))
        self.cases = {c["id"]: c for part in (self.train, self.test) for rows in part.values() for c in rows}
        self.types = {t["type"]: t for t in self.map["types"]}

    def viewer(self, t: dict):
        return gate.viewer(t["criteria"], self.labels if t["kind"] == "model" else None)

    def context(self, ctype: str):
        t = self.types[ctype]
        rule = gate.APPROVE_ALL if t["approve_every_case"] else t["rule"]
        train_rate = (t["rule"]["train_approved"], t["rule"]["train_n"]) if "test_years" in self.map["split"] else None
        return self.test.get(ctype, []), self.viewer(t), rule, self.map["target"], self.map["strict"], train_rate, self.labelled(t)

    def labelled(self, t: dict) -> dict:
        """The questions every case of this type is already answered on: key -> question."""
        return {c["key"]: c["question"] for c in t["criteria"]} if t["kind"] == "model" else {}

    def public_map(self) -> dict:
        drop = ("covered_ids", "errors", "criteria", "rule")
        types = [{**{k: v for k, v in t.items() if k not in drop}, "errors": len(t["errors"])} for t in self.map["types"]]
        return {**self.map, "types": [t for t in types if t["later_cases"] >= 30 or t["verdict"] != "no_data"],
                "types_total": len(types)}


def load(artifacts: Path) -> dict[str, Dataset]:
    out = {}
    for y in sorted((build.ROOT / "adapters").glob("*.yaml")):
        cfg, crit_dir = build.paths(y)
        if (artifacts / cfg["slug"] / "map.json").exists():
            out[cfg["slug"]] = Dataset(artifacts / cfg["slug"], crit_dir)
    return out
