"""Writes the syslog lines a cut would cause. It returns text only; the correlation is never told what was cut."""

import random
from datetime import datetime, timedelta

from .network import Inventory, host

START = datetime(2026, 1, 15, 3, 12, 0)
SEVERITY = {"OPTICAL_LOS": 2, "LINK_DOWN": 3, "ADJ_DOWN": 4, "CKT_DOWN": 2, "CKT_ON_SPARE": 4, "FAN_FAIL": 3, "PSU_FAIL": 3, "AUTH_FAIL": 5}
LOSS = 0.02


def _line(at, site, msgid, params, text):
    sd = " ".join(f'{k}="{v}"' for k, v in params.items())
    pri = 23 * 8 + SEVERITY[msgid]
    stamp = at.strftime("%Y-%m-%dT%H:%M:%S.") + f"{at.microsecond // 1000:03d}Z"
    return f"<{pri}>1 {stamp} {host(site)} netd - {msgid} [alarm@32473 {sd}] {text}"


def simulate(inv: Inventory, cut: str):
    """All alarm lines in the two minutes after the cable section `cut` breaks, plus one unrelated failed port and three device faults."""
    rng = random.Random(f"cut-{cut}")
    events = []

    def add(after, site, msgid, params, text):
        events.append((after + rng.random() * 2, site, msgid, params, text))

    def link_down(link, after):
        for site, port, peer in ((link.a, link.a_port, link.b), (link.b, link.b_port, link.a)):
            add(after, site, "OPTICAL_LOS", {"port": port}, f"Loss of light on {port}")
            add(after + 1, site, "LINK_DOWN", {"port": port}, f"Interface {port} changed state to down")
            add(after + 3, site, "ADJ_DOWN", {"port": port}, f"Routing neighbor {host(peer)} lost on {port}")

    cut_links = {lid for lid, link in inv.links.items() if cut in link.sections}
    others = sorted(lid for lid, link in inv.links.items() if cut not in link.sections and len(link.sections) > 1)
    stray = rng.choice(others)
    for lid in sorted(cut_links):
        link_down(inv.links[lid], 0)
    link_down(inv.links[stray], 41)
    broken = cut_links | {stray}
    for c in inv.circuits.values():
        hit = [bool(broken.intersection(p)) for p in c.paths]
        if not any(hit):
            continue
        down = all(hit)
        for site in (c.a, c.z):
            msgid = "CKT_DOWN" if down else "CKT_ON_SPARE"
            text = f"Circuit {c.id} {'down' if down else 'running on its spare path, no spare left'}"
            add(6 if cut_links.intersection(*[set(p) for p in c.paths[:1]]) else 45, site, msgid, {"circuit": c.id}, text)
    for after, msgid, text in ((20, "FAN_FAIL", "Fan tray 2 failed"), (67, "PSU_FAIL", "Power supply B lost input"), (93, "AUTH_FAIL", "Login failed for user monitor")):
        add(after, rng.choice(sorted(inv.links.values(), key=lambda x: x.id)).a, msgid, {"unit": "chassis"}, text)
    events.sort(key=lambda e: e[0])
    return [_line(START + timedelta(seconds=t), site, m, p, x) for t, site, m, p, x in events if rng.random() >= LOSS]
