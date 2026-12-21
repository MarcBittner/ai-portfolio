"""Demos on a free host that sleeps when idle and has a monthly hour allowance: sweeps leave them alone.

sleeping-demos.txt lists their names, one per line. A sweep over every demo skips them (set WAKE_SLEEPING=1 to include them);
asking for one demo by name still reaches it. Regenerate the list with the host tooling after a move.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def names():
    try:
        return {l.strip() for l in open(os.path.join(HERE, "sleeping-demos.txt")) if l.strip() and not l.startswith("#")}
    except OSError:
        return set()


def awake_only(urls):
    if os.environ.get("WAKE_SLEEPING") == "1":
        return dict(urls)
    skip = names()
    return {n: u for n, u in urls.items() if n not in skip}


def url_is_sleeping(url):
    import re
    m = re.match(r"https?://([a-z0-9][a-z0-9-]*?)(?:\.demo\.tanglement\.ai|-demo\.tanglement\.(?:ai|dev))(?:[/:]|$)", url)
    return bool(m) and m.group(1) in names() and os.environ.get("WAKE_SLEEPING") != "1"
