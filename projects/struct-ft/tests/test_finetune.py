import json

from structft import docs, finetune
from structft.schemas import validate


def test_dedup_drops_noisy_copies_and_keeps_keys_unique():
    raw = docs.generate(240, 7)
    kept, dropped = finetune.dedup(raw)
    assert dropped["exact"] > 0
    assert len(kept) == len(raw) - sum(dropped.values())
    keys = [(d["kind"], d["gold"][docs.KEYS[d["kind"]]]) for d in kept]
    assert len(keys) == len(set(keys))


def test_split_is_disjoint_and_leak_free():
    ds = finetune.build()
    ids = {d["id"] for d in ds["train"]} & {d["id"] for d in ds["eval"]}
    assert not ids and ds["manifest"]["leakage"]["clean"]
    assert 0.1 < ds["manifest"]["eval"] / ds["manifest"]["kept_after_dedup"] < 0.35


def test_leakage_check_detects_planted_leaks():
    ds = finetune.build()
    leaked = dict(ds["train"][0], id="leak")
    rep = finetune.leakage(ds["train"], [leaked])
    assert rep["exact_text"] == 1 and rep["shared_primary_key"] == 1 and not rep["clean"]
    noisy = dict(ds["train"][0], id="noisy", text=ds["train"][0]["text"].upper() + " ")
    assert finetune.leakage(ds["train"], [noisy])["near_duplicate"] == 1


def test_build_is_deterministic():
    assert finetune.build()["manifest"] == finetune.build()["manifest"]


def test_written_jsonl_is_chat_format_with_valid_gold(tmp_path):
    finetune.write(tmp_path)
    rows = [json.loads(line) for line in (tmp_path / "train.jsonl").read_text().splitlines()]
    assert rows
    for r in rows:
        roles = [m["role"] for m in r["messages"]]
        assert roles == ["system", "user", "assistant"]
        assert validate(r["meta"]["kind"], json.loads(r["messages"][2]["content"])) == []
    assert (tmp_path / "manifest.json").exists() and (tmp_path / "eval_docs.json").exists()


def test_committed_data_matches_a_fresh_build():
    assert finetune.load_manifest() == finetune.build()["manifest"]
