"""Many random nights through the real merge, each compared with a full load of the source."""

import json
import random
from pathlib import Path
from tempfile import TemporaryDirectory

from . import compare, data, lake, readers

RESULT_FILE = Path(__file__).with_name("random_nights.json")


def random_night(seed: int) -> tuple[list[dict], list[dict]]:
    rng = random.Random(seed)
    template = data.before_rows()[0]
    plants, months = data.PLANTS[-2:], data.MONTHS[-2:]

    def order(order_id: int, seq: int) -> dict:
        return {
            **template,
            "order_id": order_id,
            "plant": rng.choice(plants),
            "month": rng.choice(months),
            "stage": rng.choice(data.STAGES),
            "pieces": rng.randrange(1, 100),
            "change_seq": seq,
        }

    before = [order(n, n) for n in range(1, rng.randrange(8, 30))]
    alive = {r["order_id"]: r for r in before}
    changes: list[dict] = []
    next_id, seq = 100, 1000
    for _ in range(rng.randrange(1, 25)):
        seq += 1
        op = rng.choice(["insert", "update", "update", "delete"])
        if op == "insert" or not alive:
            next_id += 1
            alive[next_id] = order(next_id, seq)
            changes.append(data.change(alive[next_id], seq, "insert"))
            continue
        key = rng.choice(sorted(alive))
        new = {"pieces": rng.randrange(1, 100), "stage": rng.choice(data.STAGES)}
        changes.append(data.change(alive[key], seq, op, **(new if op == "update" else {})))
        if op == "delete":
            del alive[key]
        else:
            alive[key] = {**alive[key], **new, "change_seq": seq}
    changes += [dict(rng.choice(changes)) for _ in range(rng.randrange(0, 4))]
    # A change from before tonight, sent again with old values.
    for row in rng.sample(before, rng.randrange(0, 3)):
        changes.append(data.change(row, row["change_seq"], "update", pieces=999))
    rng.shuffle(changes)
    return before, changes


def one(seed: int) -> bool:
    before, changes = random_night(seed)
    source = data.apply_at_source(before, changes)
    cut = random.Random(seed).randrange(len(changes) + 1)
    with TemporaryDirectory(prefix="changeload-") as folder:
        old_path, new_path = str(Path(folder, "old")), str(Path(folder, "new"))
        lake.full_load(old_path, source)
        lake.full_load(new_path, before)
        for batch in (changes[:cut], changes[cut:]):
            if batch:
                lake.merge_changes(new_path, batch)
        old, new = lake.read_rows(old_path), lake.read_rows(new_path)
        lake.merge_changes(new_path, changes)
        twice = lake.read_rows(new_path)
    each_reader = all(
        all(line["same"] for line in compare.compare(see_old, see_new, see_old))
        for see_old, see_new in (
            (readers.visible(r, old), readers.visible(r, new)) for r in readers.READERS.values()
        )
    )
    return each_reader and compare.live(old) == compare.live(new) and new == twice


def check(nights: int) -> dict:
    return {"nights": nights, "equal": sum(one(seed) for seed in range(nights))}


if __name__ == "__main__":
    result = check(200)
    RESULT_FILE.write_text(json.dumps(result))
    print(result)
    raise SystemExit(0 if result["equal"] == result["nights"] else 1)
