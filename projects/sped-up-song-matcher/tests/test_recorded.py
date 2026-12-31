"""The committed results and sounds have to agree with each other and with the rule."""

import json
from pathlib import Path

from songmatch.judge import bar_from_checks

DATA = Path(__file__).parent.parent / "data"
RESULT = json.loads((DATA / "results.json").read_text())


def test_every_changed_copy_of_every_shelf_tune_is_recorded():
    seen = {(c["piece"], c["speed"], c["key"]) for c in RESULT["clips"]}
    assert len(seen) == len(RESULT["clips"]) == 20 * len(RESULT["speeds"]) * len(RESULT["keys"])
    assert RESULT["speeds"][0] == 80 and RESULT["speeds"][-1] == 125
    assert RESULT["keys"] == list(range(-4, 5))


def test_training_checking_and_shelf_tunes_share_no_seed():
    lo, hi = RESULT["train_seeds"]
    check = set(range(RESULT["check_seeds"][0], RESULT["check_seeds"][1] + 1))
    shelf = {p["seed"] for p in RESULT["pieces"]}
    assert not check & shelf
    assert not [s for s in check | shelf if lo <= s <= hi]


def test_bars_come_from_the_checking_tunes():
    for method, bar in RESULT["bars"].items():
        assert bar == bar_from_checks(RESULT["check_best_wrong"][method], RESULT["false_name_rate"])


def test_each_clip_is_an_mp3_inside_its_pack():
    sizes = {p["number"]: 0 for p in RESULT["pieces"]}
    packs = {n: (DATA / "sounds" / f"{n:02d}.pack").read_bytes() for n in sizes}
    for clip in RESULT["clips"]:
        head = packs[clip["piece"]][clip["at"] : clip["at"] + 3]
        assert head == b"ID3" or (head[0] == 0xFF and head[1] & 0xE0 == 0xE0)
        sizes[clip["piece"]] += clip["bytes"]
    assert sizes == {n: len(p) for n, p in packs.items()}
