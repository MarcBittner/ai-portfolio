import hashlib


def in_new(release: str, user: int, share_percent: int) -> bool:
    """A user keeps the same place for a release, so a larger share only adds users."""
    digest = hashlib.sha256(f"{release}:{user}".encode()).digest()
    return int.from_bytes(digest[:8], "big") % 10000 < share_percent * 100
