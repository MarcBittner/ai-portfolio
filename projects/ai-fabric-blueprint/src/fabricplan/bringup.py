"""Checks what the switches report on the floor (LLDP neighbours, receive power) against the port map."""
from __future__ import annotations

from .blueprint import links_of, local_view
from .topology import Spec

DEFAULT_MIN_RX_DBM = -6.0


def expected_rows(spec: Spec, device: str) -> dict[str, tuple[str, str, str]]:
    rows = local_view(links_of(spec, device), device)
    if not rows:
        raise ValueError(f"{device} is not in this blueprint")
    return {port: (peer, peer_port, link.media) for port, peer, peer_port, link in rows}


def parse(text: str) -> tuple[list[dict], list[str]]:
    """One line a port: `local_port neighbour neighbour_port [rx_dbm]`, or `local_port down`."""
    rows, bad = [], []
    for number, line in enumerate(text.splitlines(), 1):
        parts = line.split()
        if not parts or parts[0].startswith("#"):
            continue
        try:
            if len(parts) == 2 and parts[1].lower() == "down":
                rows.append({"port": parts[0], "peer": None, "peer_port": None, "rx": None})
            elif len(parts) in (3, 4):
                rows.append({"port": parts[0], "peer": parts[1], "peer_port": parts[2],
                             "rx": float(parts[3]) if len(parts) == 4 else None})
            else:
                raise ValueError
        except ValueError:
            bad.append(f"line {number}: {line.strip()[:80]}")
    return rows, bad


def check(spec: Spec, device: str, text: str, min_rx: float = DEFAULT_MIN_RX_DBM) -> dict:
    want = expected_rows(spec, device)
    rows, bad = parse(text)
    seen = {r["port"]: r for r in rows}
    owner = {(peer, peer_port): port for port, (peer, peer_port, _) in want.items()}
    findings = []

    def add(port: str, kind: str, detail: str, action: str) -> None:
        findings.append({"port": port, "kind": kind, "detail": detail, "action": action})

    handled: set[str] = set()
    for port, (peer, peer_port, media) in want.items():
        got = seen.get(port)
        if got is None:
            add(port, "not reported", f"expected {peer} {peer_port}; the paste has no line for this port",
                "Re-run the collection for this port before signing it off.")
            continue
        if got["peer"] is None:
            add(port, "link down", f"expected {peer} {peer_port}",
                f"Check both ends of the {media} are seated, then clean or swap it.")
            continue
        if (got["peer"], got["peer_port"]) != (peer, peer_port):
            other = owner.get((got["peer"], got["peer_port"]))
            back = seen.get(other or "")
            if other and back and (back["peer"], back["peer_port"]) == (peer, peer_port):
                if port not in handled:
                    add(f"{port} and {other}", "swapped pair",
                        f"{port} reaches {got['peer']} {got['peer_port']}, {other} reaches {peer} {peer_port}",
                        f"Swap the two cables at {device}.")
                    handled.update({port, other})
            else:
                add(port, "wrong neighbour", f"expected {peer} {peer_port}, found {got['peer']} {got['peer_port']}",
                    f"Trace the cable and move it to {peer} {peer_port}.")
        if got["rx"] is not None and got["rx"] < min_rx:
            add(port, "low light", f"receive power {got['rx']} dBm is below {min_rx} dBm",
                "Clean the fibre ends and re-test; then swap the transceiver, then the trunk.")
    for port in seen:
        if port not in want:
            add(port, "unexpected port", "the blueprint has nothing on this port", "Remove the cable or update the plan.")

    flagged: set[str] = set()
    for item in findings:
        flagged.update(item["port"].split(" and "))
    return {
        "device": device,
        "expected": len(want),
        "clean": len(set(want) - flagged),
        "findings": findings,
        "unreadable": bad,
        "passed": not findings and not bad,
    }


def sample(spec: Spec, device: str) -> str:
    """What a first-day walk of one switch could look like: a swapped pair, a dead link, a dim optic, a mis-patch."""
    want = list(expected_rows(spec, device).items())
    out = [[port, peer, peer_port, "-2.1"] for port, (peer, peer_port, _) in want]
    n = len(out)
    if n >= 8:
        a, b = 2, 5
        out[a][1:3], out[b][1:3] = out[b][1:3], out[a][1:3]
        out[n // 3] = [out[n // 3][0], "down"]
        out[n // 2][3] = "-9.4"
        out[n - 2][1:3] = ["gpu-9999", "rail1"]
    header = f"# {device}: local_port neighbour neighbour_port rx_dbm\n"
    return header + "\n".join(" ".join(row) for row in out) + "\n"
