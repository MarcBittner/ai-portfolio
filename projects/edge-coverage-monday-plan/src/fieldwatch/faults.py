"""Groups the sites that do not watch, or soon will not, by the one fix that brings them back."""
from __future__ import annotations

from dataclasses import dataclass, field

from .log import CLOCK_LIMIT_MS, ENOUGH_FRAMES, Log, Site, watching

CERT_WARNING_DAYS = 7
HOT_C = 88
RECENT = 24


@dataclass(frozen=True)
class Kind:
    title: str
    fix: str
    skill: str
    days: float  # work of one engineer
    wait: int  # hours after the work until the sites are back
    pictures: bool = False  # somebody has to look at live video


KINDS = {
    "release": Kind("Agent {agent} stops the model", "Roll these sites back to the agent that works", "edge", 0.5, 2),
    "stopped": Kind("The model has stopped", "Restart the model and find out why", "edge", 1, 0),
    "slow": Kind("Frames are dropped, and the box is not hot", "Find out what takes the box's computing time", "edge", 1, 0),
    "frozen": Kind("The picture is frozen", "Look at the live picture and reset the camera feed", "edge", 1, 0, pictures=True),
    "clock": Kind("The clock is wrong, the cloud refuses the events", "Point the sites to a time server that they can reach", "edge", 0.5, 1),
    "heat": Kind("The box is too hot and drops frames", "Send a technician to clean or move the box", "edge", 0.5, 48),
    "uplink": Kind("The line to the cloud is down, the buffer fills", "Ship a mobile router and switch the site over", "network", 1, 24),
    "silent": Kind("No sign of life", "Call the site, then bring the box back", "network", 1, 4),
    "certificate": Kind("The device certificate runs out", "Issue and roll out new certificates", "cloud", 1, 0),
}


@dataclass
class Hit:
    since: int  # hour of the log when it began
    starts: float  # hours from now until cameras are lost; 0 when they already are
    lost: float  # share of the cameras' time that is lost from then on
    evidence: str


@dataclass
class Fault:
    id: str
    kind: str
    title: str
    fix: str
    skill: str
    days: float
    wait: int
    needs_eu: bool
    sites: dict[str, Hit] = field(default_factory=dict)

    @property
    def since(self) -> int:
        return min(h.since for h in self.sites.values())


def _since(site: Site, wrong) -> int:
    """First hour of the unbroken run of wrong hours at the end of the log."""
    at = site.last.hour
    for row in reversed(site.rows):
        if not wrong(row):
            break
        at = row.hour
    return at


def _buffer(site: Site) -> tuple[float, float]:
    """Hours until the buffer is full and GB an hour, from the straight line through the hours in which it grew."""
    rows = site.rows
    first = len(rows) - 1
    while first > 0 and len(rows) - first < 48 and rows[first - 1]["buffer_gb"] < rows[first]["buffer_gb"]:
        first -= 1
    run = rows[first:]
    if len(run) < 3:
        return float("inf"), 0.0
    n = len(run)
    mean_h, mean_g = sum(r.hour for r in run) / n, sum(r["buffer_gb"] for r in run) / n
    slope = sum((r.hour - mean_h) * (r["buffer_gb"] - mean_g) for r in run) / sum((r.hour - mean_h) ** 2 for r in run)
    if slope <= 0:
        return float("inf"), 0.0
    return max(0.0, (site.last["buffer_max_gb"] - site.last["buffer_gb"]) / slope), slope


def find_faults(log: Log) -> list[Fault]:
    now = max(s.last.hour for s in log.sites.values())
    found: dict[str, Fault] = {}

    def add(kind: str, group: str, site: Site, hit: Hit, **words: str) -> None:
        k = KINDS[kind]
        eu = k.pictures and site.region.startswith("eu-")
        key = f"{kind}:{group}"
        if key not in found:
            found[key] = Fault(key, kind, k.title.format(**words), k.fix, k.skill, k.days, k.wait, eu)
        found[key].needs_eu |= eu
        found[key].sites[site.name] = hit

    alive = [s for s in log.sites.values() if s.last.hour == now]
    still = {s.name for s in alive if s.last["fps_got"] / s.last["fps_want"] < 0.05}

    def blamed(agent: str) -> bool:
        """A release is the cause when most sites that have it stopped, more than one did, and most others run.

        With no other release to compare, the sites themselves must have run another one earlier in the log.
        """
        mine = [s for s in alive if s.last.agent == agent]
        others = [s for s in alive if s.last.agent != agent]
        stopped = sum(s.name in still for s in mine)
        if stopped < 2 or stopped / len(mine) <= 0.5:
            return False
        if not others:
            return any(r.agent != agent for s in mine for r in s.rows)
        return sum(s.name in still for s in others) / len(others) < 0.2

    for site in log.sites.values():
        row = site.last
        cert_hours = 24 * (row["cert_days"] - (now - row.hour) // 24)  # the agent counts whole days, so a silent box loses whole days
        if cert_hours <= CERT_WARNING_DAYS * 24:
            add("certificate", site.region, site, Hit(now, max(0.0, cert_hours), 1.0, f"cert_days {row['cert_days']:g}"))
        if row.hour < now:
            add("silent", site.name, site, Hit(row.hour + 1, 0, 1.0, f"no line for {now - row.hour} hours"))
            continue
        if site.name in still:
            hit = Hit(_since(site, lambda r: r["fps_got"] / r["fps_want"] < 0.05), 0, 1.0,
                      f"fps_got {row['fps_got']:g} of {row['fps_want']:g} with agent {row.agent}")
            if blamed(row.agent):
                add("release", row.agent, site, hit, agent=row.agent)
            else:
                add("stopped", site.name, site, hit)
        elif row["changed_pct"] == 0:
            add("frozen", site.region, site, Hit(_since(site, lambda r: r["changed_pct"] == 0), 0, 1.0, f"changed_pct 0 at fps_got {row['fps_got']:g}"))
        elif abs(row["clock_ms"]) > CLOCK_LIMIT_MS:
            recent = [r for r in site.rows if r.hour > now - RECENT]
            lost = 1 - sum(watching(r) for r in recent) / len(recent) if watching(row) > 0 else 1.0
            if lost > 0:
                add("clock", site.region, site, Hit(_since(site, lambda r: abs(r["clock_ms"]) > CLOCK_LIMIT_MS), 0, lost,
                                                    f"clock_ms {row['clock_ms']:,.0f}, rejected {row['rejected']:g} of {row['events']:g} events"))
        else:
            recent = [r for r in site.rows if r.hour > now - RECENT]
            slow = [r for r in recent if r["fps_got"] / r["fps_want"] < ENOUGH_FRAMES]
            if slow:
                lost = 1 - sum(watching(r) for r in recent) / len(recent)
                hot = max(r["gpu_c"] for r in slow)
                kind = "heat" if hot >= HOT_C else "slow"
                add(kind, site.name, site, Hit(slow[0].hour, 0, lost, f"gpu_c up to {hot:g}, fps_got down to {min(r['fps_got'] for r in slow):g}"))
        if row["queued"] > 0 and row["buffer_gb"] > 0:
            left, slope = _buffer(site)
            if row["buffer_gb"] >= row["buffer_max_gb"]:
                left = 0.0
            if left != float("inf"):
                add("uplink", site.name, site, Hit(_since(site, lambda r: r["queued"] > 0), left, 1.0,
                                                   f"buffer_gb {row['buffer_gb']:g} of {row['buffer_max_gb']:g}, {slope:.1f} GB more each hour"))
    return sorted(found.values(), key=lambda f: (f.since, f.id))
