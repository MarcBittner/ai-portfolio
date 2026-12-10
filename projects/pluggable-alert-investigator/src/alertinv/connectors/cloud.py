"""Cloud account audit log."""

from alertinv.schema import Connector, Event, epoch


def parse(raw: dict) -> Event:
    return Event(
        id=raw["eventID"],
        ts=epoch(raw["eventTime"]),
        source="cloud",
        action="api_call",
        outcome="denied" if raw.get("errorCode") else "success",
        user=raw["userIdentity"]["userName"],
        ip=raw["sourceIPAddress"],
        target=raw["eventName"],
    )


def _row(eid: str, at: str, user: str, ip: str, name: str) -> dict:
    return {"eventID": eid, "eventTime": f"2026-03-04T{at}Z", "userIdentity": {"userName": user}, "sourceIPAddress": ip, "eventName": name}


def sample() -> list[dict]:
    return [
        _row("aud-1", "08:20:00", "dana", "192.0.2.14", "ListBuckets"),
        _row("aud-2", "09:11:04", "dana", "203.0.113.50", "CreateAccessKey"),
        _row("aud-3", "09:12:40", "dana", "203.0.113.50", "AttachUserPolicy:AdministratorAccess"),
        _row("aud-4", "10:21:00", "sam", "198.51.100.7", "DescribeInstances"),
        _row("aud-5", "11:45:00", "lee", "198.51.100.7", "ListBuckets"),
    ]


CONNECTOR = Connector("cloud", "Cloud audit log", "Cloud", "what the session did in the cloud account", parse, sample)
