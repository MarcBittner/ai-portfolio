"""One night, both ways, as one reader may see it."""

from pathlib import Path
from tempfile import TemporaryDirectory

from . import compare, data, lake, readers


def run_night(
    name: str, reader_key: str, before: list[dict] | None = None, night: data.Night | None = None
) -> dict:
    reader = readers.READERS[reader_key]
    before = data.before_rows() if before is None else before
    night = night or data.night(name)
    source = data.apply_at_source(before, night.changes)
    with TemporaryDirectory(prefix="changeload-") as folder:
        old_path, new_path = str(Path(folder, "old")), str(Path(folder, "new"))
        written = lake.full_load(old_path, source)
        lake.full_load(new_path, before)
        merged = lake.merge_changes(new_path, night.changes)
        old, new = lake.read_rows(old_path), lake.read_rows(new_path)
        again = lake.merge_changes(new_path, night.changes)
        twice = lake.read_rows(new_path)
        history = lake.operations(new_path)

    def see(rows):
        return readers.visible(reader, rows)

    lines = compare.compare(see(old), see(new), see(before))
    load = None
    # Load sizes count every row and change, so only a reader who may see all of them gets them.
    if readers.sees_everything(reader):
        load = {
            "old": {"read": len(source), "written": written},
            "new": {
                "read": len(night.changes),
                "written": merged["num_output_rows"],
                "changed": merged["num_target_rows_inserted"] + merged["num_target_rows_updated"],
                "copied": merged["num_target_rows_copied"],
            },
            "again_changed": again["num_target_rows_inserted"] + again["num_target_rows_updated"],
            "history": history,
        }
    return {
        "night": name,
        "reader": reader_key,
        "equal": all(line["same"] for line in lines),
        "rows_equal": compare.live(see(old)) == compare.live(see(new)),
        "rows_compared": len(compare.live(see(old))),
        "again_identical": see(new) == see(twice),
        "lines": lines,
        "load": load,
        "why": why(name, night, see(before)),
        "changes": [_shown(c) for c in see(night.changes)],
    }


def _shown(change: dict) -> dict:
    keys = ("arrived", "change_seq", "op", "order_id", "plant", "month", "pieces")
    return {k: change[k] for k in keys}


def why(name: str, night: data.Night, seen_before: list[dict]) -> str:
    """One sentence on the order the night is about, only for a reader who may see it."""
    mine = [c for c in night.changes if c["order_id"] == night.focus]
    if night.focus not in {r["order_id"] for r in seen_before} or not mine:
        return "The change number decides which change is newest, not the time it arrives."
    newest = max(mine, key=lambda c: c["change_seq"])
    order = f"Order {night.focus}"
    if name == "late":
        older, last = min(mine, key=lambda c: c["change_seq"]), mine[-1]
        return (
            f"{order}: change {newest['change_seq']} ({newest['pieces']} pieces) arrived at "
            f"{mine[0]['arrived']} and the older change {older['change_seq']} "
            f"({older['pieces']} pieces) at {last['arrived']}; the higher change number decides, "
            f"so {newest['pieces']} pieces stay, because arriving last does not make a change newer."
        )
    if name == "deleted":
        return (
            f"{order} was deleted in the order system (change {newest['change_seq']}); the new "
            "way marks the row as deleted and leaves it out of the totals, so an older change "
            "with a lower number cannot bring it back."
        )
    if name == "twice":
        return (
            f"{order}: change {newest['change_seq']} arrived {len(mine)} times; it is applied "
            "once, because a copy does not have a higher change number."
        )
    return (
        f"{order}: its changes arrived in the order they were made; the change number still "
        "decides, because another night they may not."
    )
