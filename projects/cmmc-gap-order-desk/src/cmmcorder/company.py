"""A made-up 50-person company. Every state and hour figure here is invented."""
from .rules import REQS

_NOT_MET = """3.1.4:8 3.1.5:24 3.1.7:10 3.1.8:2 3.1.9:2 3.1.10:2 3.1.11:4 3.1.12:16 3.1.20:6 3.1.22:3 3.3.1:40 3.3.2:8
3.3.3:4 3.3.4:4 3.3.5:30 3.3.6:8 3.3.7:2 3.3.8:6 3.3.9:3 3.4.1:40 3.4.2:40 3.4.4:6 3.4.8:60 3.4.9:8 3.5.5:3 3.5.6:3 3.5.8:1
3.6.1:24 3.6.3:10 3.7.3:2 3.8.4:6 3.8.5:4 3.8.8:4 3.8.9:6 3.10.3:2 3.10.4:4 3.11.1:16 3.11.2:16 3.12.1:24 3.12.2:12
3.13.7:3 3.13.9:2 3.13.10:8 3.13.14:4 3.14.6:30"""
_PARTIAL = "3.5.3:20 3.13.11:40"

DEFAULT_HOURS = 8
WEEK_HOURS = 30
CONTRACT_DAYS = 150


def _pairs(text):
    return {k: int(v) for k, v in (p.split(":") for p in text.split())}


OPEN = {**dict.fromkeys(_pairs(_NOT_MET), "no"), **dict.fromkeys(_pairs(_PARTIAL), "partial")}
HOURS = {r["id"]: DEFAULT_HOURS for r in REQS} | _pairs(_NOT_MET) | _pairs(_PARTIAL)
