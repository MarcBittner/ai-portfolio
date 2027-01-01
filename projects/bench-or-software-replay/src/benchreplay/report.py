"""Turns a verdict into the words the leader reads and the note that goes out."""

from . import engine, replay

ALL = engine.MOMENTS


def ms(us: int) -> str:
    return f"{us / 1000:.1f} ms"


def ranges(moments: list[int]) -> str:
    """Moments as text: "1.1 to 1.6 ms"."""
    spans = []
    for m in moments:
        if spans and m == spans[-1][1] + 1:
            spans[-1][1] = m
        else:
            spans.append([m, m])
    return ", ".join(f"{a / 10:.1f} ms" if a == b else f"{a / 10:.1f} to {b / 10:.1f} ms" for a, b in spans)


def outcome(wait_us: int, two_us: int) -> str:
    if two_us:
        return f"two computers commanded for {ms(two_us)}"
    return f"the valve waited {ms(wait_us)}"


def green_reruns(red: int) -> int:
    """Of 100 tries of three reruns at random moments, how often all three are green."""
    return round(100 * ((ALL - red) / ALL) ** 3)


def sentence(v: replay.Verdict) -> str:
    n = len(v.red)
    fails = f"it fails at {n} of {ALL} moments of the power cut"
    if v.answer == "some":
        return (
            f"Our software: {fails}. Do not rerun it: three reruns would all come back green "
            f"{green_reruns(n)} times out of 100."
        )
    if v.answer == "every":
        return f"Our software: {fails}. A rerun will not help."
    if v.answer == "bench":
        return "Our bench: kept within its limits it passes, at this moment and at all 100. Give it to the lab."
    if v.answer == "both":
        return f"Both: our bench caused this red run, and our software also fails on its own at {n} of {ALL} moments."
    if v.gaps:
        lost = sum(g.how_many for g in v.gaps)
        return f"Cannot tell yet: {lost} records are missing from this run. Get them before anyone is blamed."
    return "Cannot tell yet: the replay does not match what the bench measured."


def goes_to(v: replay.Verdict) -> str:
    parts = " and the ".join(dict.fromkeys(f.part for f in v.out_of_limits))
    lab = f"the lab: check the {parts} on bench {v.bench_no}"
    return {
        "some": "the flight software team",
        "every": "the flight software team",
        "bench": lab,
        "both": f"{lab}. Also the flight software team",
        "cannot": f"the lab: send the missing logs of bench {v.bench_no}",
    }[v.answer]


def missing_lines(v: replay.Verdict) -> list[str]:
    return [f"{g.source}: {g.how_many} records, counts {g.first} to {g.last}" for g in v.gaps]


def evidence(v: replay.Verdict) -> list[str]:
    recorded = outcome(v.recorded.wait_us, v.recorded.two_us)
    if v.answer == "cannot":
        if v.gaps:
            return [
                f"The bench measured this: {recorded}.",
                "Missing: " + "; ".join(missing_lines(v)) + ".",
                "A lost record looks just like a silent computer, so nothing is concluded from this run.",
            ]
        return [
            f"The bench measured this: {recorded}.",
            f"Played again as recorded: {outcome(v.as_recorded.wait_us, v.as_recorded.two_us)}.",
            "Something happened that no log of this run shows. Get computer B's own timing log.",
        ]
    as_recorded = f"Played again as recorded: red again, {outcome(v.as_recorded.wait_us, v.as_recorded.two_us)}. The bench measured: {recorded}."
    w = v.within_limits
    after = f"{'still red' if w.red else 'green'}, {outcome(w.wait_us, w.two_us)}"
    if v.out_of_limits:
        faults = "; ".join(f"{f.measured} (promised: {f.promised})" for f in v.out_of_limits)
        tail = " So the bench fault did not cause this red." if w.red else ""
        bench = f"Bench out of limits: {faults}. Brought back within them: {after}.{tail}"
    else:
        bench = (
            f"The bench kept its promises: slowest message {v.worst_message_us / 1000:.2f} ms (limit 0.70), "
            f"clock {abs(v.clock_us) / 1000:.2f} ms off (limit 0.10), power gone {v.power_lag_us / 1000:.2f} ms "
            f"after the cut (limit 0.20). Played again that way: {after}."
        )
    n, old = len(v.red), len(v.released_red)
    moments = f"All {ALL} moments: build {v.build} is red at {n}"
    if 0 < n < ALL:
        moments += f" ({ranges(v.red)} into the cycle)"
    if v.build != v.released:
        moments += f". The last released build, {v.released}, is red at {old}"
        if n and old:
            moments += ", so the new build did not bring this"
    return [as_recorded, bench, moments + "."]


def behaviour(build: str) -> list[str]:
    """Read from the compiled code of the build."""
    plan = engine.sends(build)
    what = {engine.SOL: "the sign of life", engine.CMD: "the valve command", 3: "the sign of life and the valve command in one message"}
    lib = engine.computers(build)
    return [
        "A sends " + ", then ".join(f"{what[kind]} at {at / 1000:.1f} ms" for at, kind in plan) + " of each 10 ms cycle.",
        f"B takes over after {engine.cycles_before_takeover(build)} cycles without a sign of life.",
        f"B's first command leaves {lib.fc_command_delay_us() / 1000:.1f} ms after its look.",
    ]


def difference(build: str, released: str) -> list[str]:
    if build == released:
        return [f"This run used the released build, {released}."]
    new, old = behaviour(build), behaviour(released)
    changed = [line for pair in zip(old, new) if pair[0] != pair[1] for line in (f"{released}: {pair[0]}", f"{build}: {pair[1]}")]
    return changed or [f"Builds {released} and {build} behave the same here."]


def play_again(v: replay.Verdict) -> list[str]:
    at = f"Build {v.build}, cut A's power {{}} ms into the 10 ms cycle"
    measured = (
        f"slowest message {v.worst_message_us / 1000:.2f} ms, clock {v.clock_us / 1000:.2f} ms off, "
        f"power gone {v.power_lag_us / 1000:.2f} ms after the cut"
    )
    if v.answer == "cannot":
        missing = missing_lines(v) or ["computer B's own timing log for this run"]
        return ["Not possible yet. Get these first:", *missing]
    lines = []
    if v.answer in ("bench", "both"):
        lines.append(f"The red run: {at.format(v.moment / 10)}, bench as it was: {measured}.")
    if v.answer != "bench":
        moment = v.red[len(v.red) // 2] / 10
        lines.append(f"The software fault: {at.format(moment)}, bench within its limits.")
    return lines


def note(v: replay.Verdict, when: str) -> str:
    software, bench = v.answer in ("some", "every", "both"), v.answer in ("bench", "both")
    to = goes_to(v)
    lines = [
        f"TO: {to[0].upper()}{to[1:]}",
        f"RUN: {when}, bench {v.bench_no}, build {v.build}, power cut {v.moment / 10:.1f} ms into the cycle",
        "All of this is made up: vehicle, computers, builds and benches.",
        "",
        "ANSWER",
        sentence(v),
        "",
        "WHAT FAILED",
        f"The test cuts the power of computer A. The bench measured: {outcome(v.recorded.wait_us, v.recorded.two_us)}.",
        "It fails if the valve waits more than 40.0 ms, or if two computers command at once.",
        "",
        "EVIDENCE",
        *[f"- {line}" for line in evidence(v)],
    ]
    if software:
        lines += [
            "",
            "AT WHICH MOMENTS",
            f"Build {v.build}: {len(v.red)} of 100, {ranges(v.red)} into the cycle.",
            "",
            "WHAT DIFFERS FROM THE RELEASED BUILD",
            *difference(v.build, v.released),
        ]
    if bench:
        lines += ["", "FOR THE LAB"]
        lines += [f"- {f.part}, bench {f.bench_no}: {f.measured}. Promised: {f.promised}." for f in v.out_of_limits]
    lines += ["", "HOW TO PLAY IT AGAIN", *play_again(v)]
    lines += [
        "",
        "WHAT IS NOT KNOWN",
        "No flight computer stands behind this result. Both computers are played by a simulation.",
    ]
    if software:
        lines.append("The real bench has not yet cut the power at a chosen moment to confirm it.")
    if bench:
        lines.append("Why the part is out of its limits, and since when.")
    if v.answer == "cannot":
        lines.append("Whether the fault is in the software or in the bench.")
    return "\n".join(lines) + "\n"
