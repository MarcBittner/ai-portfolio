"""An invented fleet of sculpture controllers, the rules that read its telemetry, and the update gate."""

import math

CERT_WARN_DAYS = 30
CERT_MIN_FOR_UPDATE = 14
HEARTBEAT_LATE_S = 180

SITES = [
    ("harbor", "Harbor lobby wall", 36),
    ("atrium", "Airport atrium wave", 48),
    ("museum", "Museum stair column", 24),
    ("tower", "Office tower ribbon", 40),
    ("arena", "Arena concourse screen", 32),
    ("hotel", "Hotel reception panel", 20),
    ("campus", "Campus library mobile", 16),
    ("station", "Transit hall flipwall", 24),
]

RELEASES = {
    "2.8.1": {"label": "2.8.1: bus retry fix", "defect": None},
    "2.9.0": {"label": "2.9.0: new motion engine", "defect": "arm"},
}
CURRENT = "2.8.0"

LAYERS = {
    "motor": "Motor",
    "bus": "Motor bus",
    "controller": "Controller",
    "client_network": "Client's network",
    "certificate": "VPN certificate",
    "data_feed": "Data feed",
}


def _healthy(site: str, name: str, i: int) -> dict:
    return {
        "id": f"{site}-{i:02d}",
        "site": site,
        "site_name": name,
        "hw": "arm" if (i % 3 == 0) else "x86",
        "version": CURRENT,
        "heartbeat_s": 12 + (i * 7) % 40,
        "tunnel_up": True,
        "cert_days": 60 + (i * 37 + len(name) * 11) % 300,
        "motors": 48,
        "motors_silent": 0,
        "bus_crc_per_min": 0,
        "temp_c": 44 + i % 9,
        "disk_pct": 31 + (i * 5) % 30,
        "service_restarts_1h": 0,
        "feed_age_s": 20 + i % 30,
        "on_show": i % 5 == 0,
    }


def build_fleet() -> list[dict]:
    fleet = [_healthy(s, n, i) for s, n, count in SITES for i in range(1, count + 1)]
    by_id = {c["id"]: c for c in fleet}

    by_id["harbor-07"].update(motors_silent=1)
    by_id["museum-04"].update(motors_silent=17, bus_crc_per_min=214)
    by_id["tower-12"].update(disk_pct=100, service_restarts_1h=23, temp_c=61)
    by_id["arena-09"].update(tunnel_up=False, heartbeat_s=14_700, cert_days=-1)
    by_id["campus-03"].update(feed_age_s=21_600)
    for c in fleet:
        if c["site"] == "hotel":
            c.update(tunnel_up=False, heartbeat_s=2_460)
    for cid, days in {"atrium-05": 6, "atrium-18": 11, "tower-02": 19, "station-11": 27, "hotel-04": 9}.items():
        by_id[cid]["cert_days"] = days
    return fleet


FLEET = build_fleet()
BY_ID = {c["id"]: c for c in FLEET}

# What a person would find in the logs of each faulty controller.
LOGS = {
    "harbor-07": ["motor 31 reports stall: current 1.9 A, limit 1.2 A", "motors 30 and 32 on the same bus segment answer normally", "bus checksum errors in the last minute: 0"],
    "museum-04": ["motors 32 to 48 stopped answering at the same second", "bus checksum errors in the last minute: 214", "controller CPU, disk and temperature are normal"],
    "tower-12": ["write failed: no space left on device", "motion service restarted 23 times in the last hour", "VPN tunnel is up and the data feed is fresh"],
    "arena-09": ["VPN handshake rejected: certificate has expired", "the other controllers at this site are calling home", "last good heartbeat was 4 hours ago"],
    "hotel-01": ["VPN handshake sent, no reply", "all 20 controllers at this site went quiet within one minute", "certificate is still valid; no update was pushed today"],
    "campus-03": ["last data received 6 hours ago; upstream API answers HTTP 503", "all 48 motors answer and hold their last position", "VPN tunnel is up"],
}

ADVICE = {
    "motor": "Disable the stalled motor from the studio so the piece keeps moving, and send a replacement motor with the next site visit.",
    "bus": "Ask site staff to reseat the bus cable at the first silent motor, and ship a spare segment cable and terminator.",
    "controller": "Clear the full log partition over the VPN, restart the motion service, then cap log size in the next release.",
    "client_network": "Send the venue's IT team the VPN port and endpoint to allow again; do not touch the controllers, which fail together.",
    "certificate": "Have site staff plug in the recovery stick to enroll a new certificate, and alert at 30 days so none expires again.",
    "data_feed": "Switch the piece to its offline animation and raise the failing upstream API with its owner; the hardware is fine.",
}


def rule_layer(c: dict, fleet: list[dict] = FLEET) -> str | None:
    """Reads from the outside in: a controller that cannot be reached tells us nothing about its motors."""
    if not c["tunnel_up"] or c["heartbeat_s"] > HEARTBEAT_LATE_S:
        if c["cert_days"] <= 0:
            return "certificate"
        peers = [p for p in fleet if p["site"] == c["site"]]
        down = sum(not p["tunnel_up"] for p in peers)
        return "client_network" if down > len(peers) / 2 else "controller"
    if c["disk_pct"] >= 95 or c["service_restarts_1h"] >= 5 or c["temp_c"] >= 80:
        return "controller"
    if c["motors_silent"] > 1 or c["bus_crc_per_min"] >= 20:
        return "bus"
    if c["motors_silent"] == 1:
        return "motor"
    if c["feed_age_s"] > 900:
        return "data_feed"
    return None


def incidents() -> list[dict]:
    """One incident per faulty controller, except a site-wide outage, which is one incident."""
    out, seen_sites = [], set()
    for c in FLEET:
        layer = rule_layer(c)
        if layer is None:
            continue
        if layer == "client_network":
            if c["site"] in seen_sites:
                continue
            seen_sites.add(c["site"])
            n = sum(p["site"] == c["site"] for p in FLEET)
            title, count = f"All {n} controllers stopped calling home", n
        else:
            count = 1
            title = {
                "motor": "One motor is not moving",
                "bus": f"{c['motors_silent']} motors went silent together",
                "controller": "Motion service keeps restarting",
                "certificate": "Controller stopped calling home",
                "data_feed": "Piece is frozen on old data",
            }[layer]
        out.append({"controller": c["id"], "site_name": c["site_name"], "title": title, "count": count})
    return out


def evidence(cid: str) -> list[dict]:
    return [{"id": f"E{i}", "text": t} for i, t in enumerate(LOGS[cid], 1)]


def board() -> dict:
    sites = []
    for key, name, _ in SITES:
        rows = [c for c in FLEET if c["site"] == key]
        tiles = []
        for c in rows:
            layer = rule_layer(c)
            state = "down" if not c["tunnel_up"] else "fault" if layer else "cert" if c["cert_days"] <= CERT_WARN_DAYS else "ok"
            tiles.append({"id": c["id"], "state": state, "cert_days": c["cert_days"], "heartbeat_s": c["heartbeat_s"], "version": c["version"]})
        sites.append({"name": name, "tiles": tiles, "calling_home": sum(c["tunnel_up"] for c in rows), "total": len(rows)})
    certs = sorted((c for c in FLEET if c["cert_days"] <= CERT_WARN_DAYS), key=lambda c: c["cert_days"])
    return {
        "total": len(FLEET),
        "calling_home": sum(c["tunnel_up"] for c in FLEET),
        "expiring": len(certs),
        "sites": sites,
        "incidents": incidents(),
        "certs": [
            {"id": c["id"], "site_name": c["site_name"], "days": c["cert_days"],
             "action": "renew over the VPN now" if c["tunnel_up"] else "unreachable: needs someone on site" if c["cert_days"] <= 0 else "renew as soon as the site is back"}
            for c in certs
        ],
        "releases": [{"id": k, "label": v["label"]} for k, v in RELEASES.items()],
        "current": CURRENT,
    }


def skip_reason(c: dict) -> str | None:
    if not c["tunnel_up"]:
        return "not calling home"
    if rule_layer(c):
        return "with an open fault"
    if c["cert_days"] < CERT_MIN_FOR_UPDATE:
        return f"with a certificate expiring in under {CERT_MIN_FOR_UPDATE} days"
    if c["on_show"]:
        return "inside show hours"
    return None


def canary() -> list[dict]:
    """One eligible controller per site, alternating hardware so both builds get exercised."""
    picked = []
    for i, (key, _, _) in enumerate(SITES):
        eligible = [c for c in FLEET if c["site"] == key and not skip_reason(c)]
        if eligible:
            want = "arm" if i % 2 == 0 else "x86"
            picked.append(next((c for c in eligible if c["hw"] == want), eligible[0]))
    return picked


def _soak(c: dict, release: str) -> dict:
    bad = RELEASES[release]["defect"] == c["hw"]
    return {"id": c["id"], "hw": c["hw"], "healthy": not bad, "detail": "memory climbed until the motion service was killed" if bad else "heartbeat, motors and memory normal"}


def rollout(release: str, stage: str) -> dict:
    eligible = [c for c in FLEET if not skip_reason(c)]
    skipped: dict[str, int] = {}
    for c in FLEET:
        reason = skip_reason(c)
        if reason:
            skipped[reason] = skipped.get(reason, 0) + 1
    first = canary()
    soak = [_soak(c, release) for c in first]
    failed = [s for s in soak if not s["healthy"]]
    base = {"release": release, "canary": soak, "eligible": len(eligible), "skipped": skipped}
    if failed:
        return {**base, "status": "rolled_back", "updated": 0,
                "message": f"{len(failed)} of {len(soak)} canary controllers failed. All {len(soak)} were put back on {CURRENT}; nothing else was touched."}
    if stage == "canary":
        return {**base, "status": "canary_passed", "updated": len(soak),
                "message": f"{len(soak)} of {len(soak)} canary controllers are healthy on {release}."}
    wave = max(len(soak), math.ceil(len(eligible) * 0.25))
    if stage == "wave":
        return {**base, "status": "wave_passed", "updated": wave, "message": f"{wave} controllers (a quarter of those eligible) are healthy on {release}."}
    return {**base, "status": "done", "updated": len(eligible),
            "message": f"{len(eligible)} controllers are on {release}. {len(FLEET) - len(eligible)} were left on {CURRENT} for the reasons below."}
