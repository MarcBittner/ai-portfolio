"""Identity provider sign-in and MFA log."""

from alertinv.schema import Connector, Event, epoch

TYPES = {"user.session.start": "signin", "user.mfa.push": "mfa_push"}


def parse(raw: dict) -> Event:
    return Event(
        id=raw["uuid"],
        ts=epoch(raw["published"]),
        source="identity",
        action=TYPES.get(raw["eventType"], raw["eventType"]),
        outcome="success" if raw["outcome"]["result"] == "SUCCESS" else "denied",
        user=raw["actor"]["alternateId"].split("@")[0],
        ip=raw["client"]["ipAddress"],
        target=raw["client"]["geographicalContext"]["country"],
    )


def _row(uid: str, at: str, kind: str, result: str, user: str, ip: str, country: str) -> dict:
    return {"uuid": uid, "published": f"2026-03-04T{at}Z", "eventType": kind, "outcome": {"result": result},
            "actor": {"alternateId": f"{user}@example.test"},
            "client": {"ipAddress": ip, "geographicalContext": {"country": country}}}


def sample() -> list[dict]:
    pushes = [_row(f"idp-{n}", f"09:0{n}:10", "user.mfa.push", "DENY", "dana", "203.0.113.50", "Romania") for n in range(1, 6)]
    return [
        _row("idp-0", "08:02:00", "user.session.start", "SUCCESS", "dana", "192.0.2.14", "United States"),
        *pushes,
        _row("idp-6", "09:06:30", "user.mfa.push", "SUCCESS", "dana", "203.0.113.50", "Romania"),
        _row("idp-7", "09:06:31", "user.session.start", "SUCCESS", "dana", "203.0.113.50", "Romania"),
        _row("idp-8", "10:15:02", "user.mfa.push", "SUCCESS", "sam", "198.51.100.7", "Netherlands"),
        _row("idp-9", "10:15:03", "user.session.start", "SUCCESS", "sam", "198.51.100.7", "Netherlands"),
        _row("idp-10", "11:40:12", "user.mfa.push", "SUCCESS", "lee", "198.51.100.7", "Netherlands"),
        _row("idp-11", "11:40:13", "user.session.start", "SUCCESS", "lee", "198.51.100.7", "Netherlands"),
    ]


CONNECTOR = Connector("identity", "Identity provider", "IdP", "who signed in, from where, and how MFA went", parse, sample)
