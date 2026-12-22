"""Debian-style Release file: parse it, and check age and index hashes the way a client would."""

import hashlib
from datetime import UTC, datetime
from email.utils import format_datetime, parsedate_to_datetime

INDEX = "main/binary-amd64/Packages"


def build_release(published: datetime, index: bytes, path: str = INDEX) -> str:
    return (
        f"Date: {format_datetime(published, usegmt=True)}\n"
        "Suite: stable\n"
        "SHA256:\n"
        f" {hashlib.sha256(index).hexdigest()} {len(index)} {path}\n"
    )


def parse_release(text: str) -> tuple[datetime, dict[str, tuple[str, int]]]:
    published, hashes, in_sha = None, {}, False
    for line in text.splitlines():
        if line.startswith("Date:"):
            published = parsedate_to_datetime(line[5:].strip())
        if in_sha and line.startswith(" "):
            digest, size, path = line.split()
            hashes[path] = (digest, int(size))
            continue
        in_sha = line.startswith("SHA256:")
    if published is None or not hashes:
        raise ValueError("not a Release file: missing Date or SHA256 section")
    if published.tzinfo is None:
        published = published.replace(tzinfo=UTC)
    return published, hashes


def check_mirror(release: str, index: bytes, path: str, now: datetime, max_lag_minutes: float) -> dict:
    published, hashes = parse_release(release)
    lag = (now - published).total_seconds() / 60
    want = hashes.get(path)
    hash_ok = want is not None and want == (hashlib.sha256(index).hexdigest(), len(index))
    problems = []
    if lag > max_lag_minutes:
        problems.append(f"Release file is {lag:.0f} min old (limit {max_lag_minutes:.0f})")
    if not hash_ok:
        problems.append(f"{path} does not match the SHA256 in the Release file")
    return {"lag_minutes": round(lag, 1), "hash_ok": hash_ok, "ok": not problems, "problems": problems}
