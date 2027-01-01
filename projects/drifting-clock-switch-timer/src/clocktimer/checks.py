"""Four things that must hold before the backup is trusted."""

SAME_SOURCE_NEEDS = 60  # pictures found on both feeds under one time code


def check(backup_status: str, backup: list, main: list, main_lost: float | None,
          backup_lost: float | None, expected: int = 600) -> list[dict]:
    """`backup` and `main` are (time code, picture) pairs; `backup` covers the last 10 seconds."""
    on_main = dict(main)
    both = [(picture, on_main[code]) for code, picture in backup if code in on_main]
    return [
        _row("clock", "Backup has the common clock", backup_status == "Healthy",
             "give the backup the common clock again"),
        _row("frames", "All frames of the last 10 seconds are there on backup", len(dict(backup)) >= expected,
             "find where the backup feed is losing frames"),
        _row("source", "Backup's time code is the same source as main's",
             len(both) >= SAME_SOURCE_NEEDS and all(a == b for a, b in both),
             "feed the backup from the same source and time code as main"),
        _row("together", "Backup did not lose the clock in the same second as main",
             backup_lost is None or main_lost is None or int(backup_lost) != int(main_lost),
             "put main and backup on two different clock devices"),
    ]


def _row(id_: str, name: str, ok: bool, fix: str) -> dict:
    return {"id": id_, "name": name, "ok": bool(ok), "fix": fix}


def warning(result: list[dict]) -> str:
    fixes = [c["fix"] for c in result if not c["ok"]]
    return f"Do not count on the backup. Repair first: {'; '.join(fixes)}." if fixes else ""
