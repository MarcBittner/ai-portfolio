"""Made-up logs: 32 ranks on 4 nodes of 8."""

WORLD, PER_NODE = 32, 8


def _line(t: int, rank: int, seq: int, state: str, group: str) -> str:
    return (f"12:00:{t:02d} rank={rank} node=node-{rank // PER_NODE + 1:02d} seq={seq} "
            f"op=AllReduce group={group} state={state}")


def _log(last_enter: dict[int, int], finished: int, extra: list[str]) -> str:
    lines = [_line(1, r, finished, s, "world") for s in ("enter", "done") for r in range(WORLD)]
    lines += extra
    lines += [_line(9, r, seq, "enter", "world") for r, seq in sorted(last_enter.items())]
    return "\n".join(lines)


def build() -> dict[str, dict]:
    everyone = range(WORLD)
    return {
        "gpu": {"title": "A GPU drops out", "world": WORLD,
                "log": _log({r: 4811 for r in everyone if r != 19}, 4810,
                            ["12:00:05 node=node-03 NVRM: Xid 79, GPU has fallen off the bus"])},
        "loader": {"title": "One rank is stuck before the call", "world": WORLD,
                   "log": _log({r: 912 for r in everyone if r != 6}, 911, [])},
        "network": {"title": "All arrive, nothing finishes", "world": WORLD,
                    "log": _log({r: 301 for r in everyone}, 300,
                                ["12:00:07 node=node-02 NCCL WARN Timeout waiting on net transport"])},
    }
