"""The short note for the team, from the same numbers the page shows."""

from . import checkpoints, seeds, steps


def _min(s: float) -> str:
    return f"{s / 60:.0f} min"


def write(run: str, batch: int, loaders: int, swap: bool, stop_at: int, every: int, save_s: float,
          change: str, n: int) -> str:
    fix = steps.compare_fix(run, batch, loaders, swap)
    before, after = fix["before"], fix["after"]
    found = ", ".join(f["title"][0].lower() + f["title"][1:] for f in before["findings"]) or "nothing"
    lines = ["Training runs, shared GPUs (made-up data)", "", f"1. {before['name']}. Found: {found}."]
    if "error" in after:
        lines.append(f"   Tried: {after['error']}")
    elif (after["batch"], after["loaders"], after["swapped"]) == (before["batch"], before["loaders"], False):
        lines.append(f"   No fix tried yet. {before['images_per_s']:.0f} images/s.")
    else:
        swapped = ", slow GPU swapped" if swap else ""
        lines.append(f"   Tried batch {after['batch']}, {after['loaders']} loaders{swapped}: "
                     f"{before['images_per_s']:.0f} to {after['images_per_s']:.0f} images/s "
                     f"({after['speedup']:.1f}x).")
    c = checkpoints.study(stop_at, every, save_s)
    how = f"save every {every} steps" if every else "never save"
    stopped = f"2. Machine stops at step {stop_at}: with {how} the run takes {_min(c['chosen']['total_s'])}"
    lines.append(f"{stopped}, against {_min(c['start_over']['total_s'])} starting over.")
    s = seeds.study(change, n)
    lines += [f"3. {s['name']}: {s['gap']:+.2f} points over {n} seeds each. {s['say']}"]
    return "\n".join(lines)
