"""SaaS file storage activity log. Adding this integration took this file and nothing else."""

from alertinv.schema import Connector, Event, epoch


def parse(raw: dict) -> Event:
    return Event(
        id=raw["id"],
        ts=epoch(raw["time"]),
        source="files",
        action="file_download",
        outcome="success",
        user=raw["login"],
        ip=raw["ip"],
        target=str(int(raw["file_count"])),
    )


def _row(rid: str, at: str, user: str, ip: str, count: int) -> dict:
    return {"id": rid, "time": f"2026-03-04T{at}+00:00", "login": user, "ip": ip, "file_count": count}


def sample() -> list[dict]:
    return [
        _row("box-1", "08:30:00", "dana", "192.0.2.14", 3),
        _row("box-2", "09:20:15", "dana", "203.0.113.50", 412),
        _row("box-3", "10:30:00", "sam", "198.51.100.7", 2),
        _row("box-4", "11:52:00", "lee", "198.51.100.7", 1),
    ]


CONNECTOR = Connector("files", "File storage", "SaaS", "whether data left through file downloads", parse, sample)
