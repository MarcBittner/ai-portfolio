import math
import re
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from .errors import InputError

SEVERITIES = ("critical", "high", "medium", "low")
CHANNELS = ("phone", "pager", "ticket", "email", "chat")
CLAUSES = {
    "starts_at": ("alert_fired", "case_opened"),
    "automatic_ack_counts": (False, True),
    "pause_needs": ("received_question", "any_pause"),
    "downgrades_count": ("before_deadline", "always", "never"),
}
# The reading of each clause that suits the provider best.
PROVIDER_READING = {"starts_at": "case_opened", "automatic_ack_counts": True, "pause_needs": "any_pause",
                    "downgrades_count": "always"}
MAX_CHARS = 20_000


@dataclass(frozen=True)
class Level:
    triage_minutes: int
    escalate_minutes: int
    channels: tuple[str, ...]
    target_percent: float
    credit_percent: float


@dataclass(frozen=True)
class Contract:
    service: str
    report_month: str
    report_received: date
    claim_within_days: int
    monthly_fee: float
    currency: str
    credit_cap_percent: float
    clauses: dict
    severities: dict[str, Level]
    time_zone: str
    staffed: tuple[int, int]
    contain_minutes: int
    customer_notice_hours: int
    containment: dict[str, dict] = field(default_factory=dict)
    never_contain: tuple[str, ...] = ()


class _Loader(yaml.SafeLoader):
    def compose_node(self, parent, index):
        # A few lines of nested aliases can expand to gigabytes.
        if self.check_event(yaml.events.AliasEvent):
            raise InputError("Contract: aliases (*name) are not supported")
        return super().compose_node(parent, index)


def sample_text() -> str:
    return (Path(__file__).parent / "sample" / "contract.yaml").read_text()


def _get(raw: dict, path: str):
    node = raw
    for key in path.split("."):
        if not isinstance(node, dict) or key not in node:
            raise InputError(f"Contract: {path} is missing")
        node = node[key]
    return node


def _number(raw: dict, path: str, low: float, high: float, whole: bool = True):
    v = _get(raw, path)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not low <= v <= high \
            or (whole and v != int(v)):
        raise InputError(f"Contract: {path} must be a {'whole ' if whole else ''}number from {low:g} to {high:g}")
    return int(v) if whole else float(v)


def _text(raw: dict, path: str) -> str:
    v = _get(raw, path)
    if not isinstance(v, str) or not v.strip() or len(v) > 100:
        raise InputError(f"Contract: {path} must be a short text")
    return v.strip()


def check_clause(key: str, value) -> None:
    if key not in CLAUSES:
        raise InputError(f"Contract: clock.{key} is not a known clause")
    if not any(value is a or (isinstance(a, str) and value == a) for a in CLAUSES[key]):
        options = ", ".join(str(a).lower() for a in CLAUSES[key])
        raise InputError(f"Contract: clock.{key} must be one of {options}")


def parse(text: str) -> Contract:
    if len(text) > MAX_CHARS:
        raise InputError(f"Contract: longer than {MAX_CHARS:,} characters")
    try:
        raw = yaml.load(text, Loader=_Loader)
    except (yaml.YAMLError, ValueError, RecursionError) as e:
        if isinstance(e, InputError):
            raise
        mark = getattr(e, "problem_mark", None)
        raise InputError("Contract: not valid YAML" + (f" near line {mark.line + 1}" if mark else "")) from e
    if not isinstance(raw, dict):
        raise InputError("Contract: expected fields such as monthly_fee")

    clauses = {k: _get(raw, f"clock.{k}") for k in CLAUSES}
    for k, v in clauses.items():
        check_clause(k, v)

    levels = {}
    for s in SEVERITIES:
        p = f"severities.{s}"
        channels = _get(raw, f"{p}.channels")
        if not isinstance(channels, list) or not channels or any(c not in CHANNELS for c in channels):
            raise InputError(f"Contract: {p}.channels must be a list from {', '.join(CHANNELS)}")
        levels[s] = Level(_number(raw, f"{p}.triage_minutes", 1, 100_000),
                          _number(raw, f"{p}.escalate_minutes", 1, 100_000), tuple(channels),
                          _number(raw, f"{p}.target_percent", 0, 100, whole=False),
                          _number(raw, f"{p}.credit_percent", 0, 100, whole=False))

    received = _get(raw, "report_received")
    if type(received) is not date:
        raise InputError("Contract: report_received must be a date such as 2026-12-02")
    zone = _text(raw, "our_side.time_zone")
    try:
        ZoneInfo(zone)
    except (KeyError, ValueError, OSError) as e:
        raise InputError("Contract: our_side.time_zone is not a known zone, such as America/New_York") from e
    hours = re.fullmatch(r"(\d\d):(\d\d)-(\d\d):(\d\d)", str(_get(raw, "our_side.staffed_hours")))
    start, end = (int(hours[1]) * 60 + int(hours[2]), int(hours[3]) * 60 + int(hours[4])) if hours else (0, 0)
    if not start < end <= 24 * 60:
        raise InputError('Contract: our_side.staffed_hours must look like "08:00-18:00"')

    containment = raw.get("containment") or {}
    if not isinstance(containment, dict):
        raise InputError("Contract: containment must list alert types")
    actions = {}
    for name in containment:
        if not isinstance(name, str) or not isinstance(containment[name], dict):
            raise InputError("Contract: each containment entry needs an action and minutes")
        entry = {"containment": containment[name]}
        try:
            actions[name] = {"action": _text(entry, "containment.action"),
                             "minutes": _number(entry, "containment.minutes", 0, 1440)}
        except InputError as e:
            raise InputError(f"{e} ({name[:60]})") from None
    never = raw.get("never_contain") or []
    if not isinstance(never, list) or not all(isinstance(n, str) for n in never):
        raise InputError("Contract: never_contain must be a list of asset classes")

    return Contract(
        service=_text(raw, "service"), report_month=str(_get(raw, "report_month"))[:20], report_received=received,
        claim_within_days=_number(raw, "claim_within_days", 0, 3650),
        monthly_fee=_number(raw, "monthly_fee", 0, 1e9, whole=False), currency=_text(raw, "currency"),
        credit_cap_percent=_number(raw, "credit_cap_percent", 0, 100, whole=False), clauses=clauses,
        severities=levels, time_zone=zone, staffed=(start, end),
        contain_minutes=_number(raw, "our_side.contain_minutes", 1, 100_000),
        customer_notice_hours=_number(raw, "our_side.customer_notice_hours", 1, 1440),
        containment=actions, never_contain=tuple(never))


def with_clauses(c: Contract, clauses: dict) -> Contract:
    for k, v in clauses.items():
        check_clause(k, v)
    return replace(c, clauses={**c.clauses, **clauses})
