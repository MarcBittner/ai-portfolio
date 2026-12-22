"""Edge rules, replayed over the hour in time order, and the gate for promoting them."""
from collections import defaultdict, deque

from .traffic import Attempt

MODES = ("monitor", "challenge", "block")
MAX_PLAYERS_BLOCKED = 0.005

RULES = {
    "ip_rate": ("Too many failures from one address", "More than 10 failed sign-ins from one IP in 5 minutes."),
    "network_burst": ("Failure burst from one network", "More than 40 failed sign-ins from one network in 5 minutes."),
    "scripted_client": ("One client trying many accounts",
                        "One client string fails on more than 30 accounts in 10 minutes and fails over 80% of the time."),
    "app_attestation": ("Mobile request without app attestation",
                        "A mobile sign-in that cannot prove it came from the real app."),
    "leaked_password": ("Leaked password on a new device",
                        "Correct password that is on a breach list, from a device never seen on the account."),
}


class Window:
    def __init__(self, seconds: int):
        self.seconds = seconds
        self.items: dict[str, deque] = defaultdict(deque)

    def seen(self, key: str, now: int) -> deque:
        q = self.items[key]
        while q and now - q[0][0] > self.seconds:
            q.popleft()
        return q


def matches(attempts: list[Attempt]) -> list[frozenset[str]]:
    ip, net, client = Window(300), Window(300), Window(600)
    out = []
    for a in attempts:
        hit = set()
        if len(ip.seen(a.ip, a.second)) > 10:
            hit.add("ip_rate")
        if len(net.seen(a.network, a.second)) > 40:
            hit.add("network_burst")
        tried = client.seen(a.client, a.second)
        fails = [acct for _, failed, acct in tried if failed]
        if len(set(fails)) > 30 and len(fails) > 0.8 * len(tried):
            hit.add("scripted_client")
        if a.attested is False:
            hit.add("app_attestation")
        if a.password_ok and a.leaked_password and a.new_device:
            hit.add("leaked_password")
        out.append(frozenset(hit))
        if not a.password_ok:
            ip.items[a.ip].append((a.second,))
            net.items[a.network].append((a.second,))
        client.items[a.client].append((a.second, not a.password_ok, a.account))
    return out


def outcome(hit: frozenset[str], modes: dict[str, str]) -> str:
    applied = {modes[r] for r in hit}
    return "block" if "block" in applied else "challenge" if "challenge" in applied else "allow"


def replay(attempts: list[Attempt], hits: list[frozenset[str]], modes: dict[str, str]) -> dict:
    """A challenge stops a script and costs a real player one extra step; a block stops both."""
    totals = {"taken_over": 0, "attacks": 0, "attacks_stopped": 0, "players": 0, "players_challenged": 0, "players_blocked": 0}
    minutes = [{"players": 0, "stopped": 0, "through": 0} for _ in range(60)]
    for a, hit in zip(attempts, hits):
        result = outcome(hit, modes)
        bucket = minutes[a.second // 60]
        if a.attacker:
            totals["attacks"] += 1
            stopped = result != "allow"
            totals["attacks_stopped"] += stopped
            totals["taken_over"] += a.password_ok and not stopped
            bucket["stopped" if stopped else "through"] += 1
        else:
            totals["players"] += 1
            totals["players_challenged"] += result == "challenge"
            totals["players_blocked"] += result == "block"
            bucket["players"] += 1
    return {**totals, "minutes": minutes}


def per_rule(attempts: list[Attempt], hits: list[frozenset[str]]) -> dict[str, dict]:
    players = sum(not a.attacker for a in attempts)
    out = {}
    for rule in RULES:
        matched = [a for a, h in zip(attempts, hits) if rule in h]
        real = sum(not a.attacker for a in matched)
        out[rule] = {"attacks": len(matched) - real, "players": real, "player_rate": real / players}
    return out


def refusal(rule: str, current: str, wanted: str, stats: dict) -> str:
    """Empty when the change is allowed. Loosening is always allowed."""
    step = MODES.index(wanted) - MODES.index(current)
    if step > 1:
        return "Go one step at a time: challenge real traffic first, then block."
    if wanted == "block" and step == 1 and stats["player_rate"] > MAX_PLAYERS_BLOCKED:
        return (f"Blocking would lock out {stats['players']} real sign-ins this hour "
                f"({stats['player_rate']:.1%}, limit {MAX_PLAYERS_BLOCKED:.1%}). Keep it on challenge.")
    return ""


def by_endpoint(attempts: list[Attempt]) -> list[dict]:
    out = []
    for endpoint in sorted({a.endpoint for a in attempts}):
        atk = [a for a in attempts if a.attacker and a.endpoint == endpoint]
        out.append({"endpoint": endpoint, "attacks": len(atk), "passwords_hit": sum(a.password_ok for a in atk),
                        "top_client": max({a.client for a in atk}, key=lambda c: sum(a.client == c for a in atk)),
                        "clients": len({a.client for a in atk}),
                        "without_attestation": sum(a.attested is False for a in atk)})
    return out


def sample_log(attempts: list[Attempt], hits: list[frozenset[str]], modes: dict[str, str]) -> list[dict]:
    rows = []
    for endpoint in sorted({a.endpoint for a in attempts}):
        picked = [(a, h) for a, h in zip(attempts, hits) if a.attacker and a.password_ok and a.endpoint == endpoint]
        for a, h in picked[:4]:
            rows.append({"time": f"21:{a.second // 60:02d}:{a.second % 60:02d}", "ip": a.ip, "client": a.client,
                             "endpoint": a.endpoint, "account": a.account,
                             "attestation": "n/a" if a.attested is None else "ok" if a.attested else "missing",
                             "result": outcome(h, modes)})
    return rows
