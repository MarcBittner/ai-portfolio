"""AppProject sync windows: which apply to an application, and what they allow at a given minute.

Follows SyncWindows.Matches and CanSync of Argo CD, including the OR between selectors.
"""

import re
from datetime import UTC, datetime, timedelta
from fnmatch import fnmatchcase
from zoneinfo import ZoneInfo

from .errors import InputError

_FIELDS = ((0, 59), (0, 23), (1, 31), (1, 12), (0, 6))
_MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
_DAYS = ("sun", "mon", "tue", "wed", "thu", "fri", "sat")
_NAMES = [{}, {}, {}, {m: i for i, m in enumerate(_MONTHS, 1)}, {d: i for i, d in enumerate(_DAYS)}]
_DURATION = re.compile(r"(\d+(?:\.\d+)?)(h|m|s)")


def parse_cron(text):
    parts = str(text).split()
    if len(parts) != 5:
        raise InputError(f"sync window schedule '{text}' needs five fields")
    return [(_field(p.lower(), lo, hi, names, text), p in ("*", "*/1"))
            for p, (lo, hi), names in zip(parts, _FIELDS, _NAMES, strict=True)]


def _field(part, lo, hi, names, whole):
    out = set()
    for piece in part.split(","):
        m = re.fullmatch(r"(\*|\w+)(?:-(\w+))?(?:/(\d+))?", piece)
        try:
            if not m:
                raise ValueError
            step = int(m[3] or 1)
            if m[1] == "*":
                a, b = lo, hi
            else:
                a = names[m[1]] if m[1] in names else int(m[1])
                b = (names[m[2]] if m[2] in names else int(m[2])) if m[2] else (hi if m[3] else a)
            if not (lo <= a <= b <= hi) or step < 1:
                raise ValueError
        except ValueError:
            raise InputError(f"sync window schedule '{whole}': cannot read '{piece}'") from None
        out.update(range(a, b + 1, step))
    return out


def parse_duration(text):
    found = _DURATION.findall(str(text))
    if not found or "".join(a + b for a, b in found) != str(text):
        raise InputError(f"sync window duration '{text}' is not like 8h or 1h30m")
    seconds = int(sum(float(n) * {"h": 3600, "m": 60, "s": 1}[u] for n, u in found))
    if seconds > 32 * 86400:
        raise InputError(f"sync window duration '{text}' is longer than 32 days, which this tool does not read")
    return timedelta(seconds=seconds)


class Window:
    def __init__(self, raw):
        if not isinstance(raw, dict) or raw.get("kind") not in ("allow", "deny"):
            raise InputError("a sync window needs kind: allow or kind: deny")
        self.kind = raw["kind"]
        self.schedule = str(raw.get("schedule", ""))
        self.cron = parse_cron(self.schedule)
        self.duration = parse_duration(raw.get("duration", ""))
        self.manual = bool(raw.get("manualSync"))
        self.raw = raw
        try:
            self.zone = ZoneInfo(raw.get("timeZone") or "UTC")
        except (KeyError, ValueError, OSError):
            raise InputError(f"unknown sync window time zone '{raw.get('timeZone')}'") from None

    def matches(self, app):
        spec = app.get("spec", {})
        dest = spec.get("destination") or {}
        tests = [
            (self.raw.get("applications"), [app["metadata"]["name"]]),
            (self.raw.get("clusters"), [dest.get("name"), dest.get("server")]),
            (self.raw.get("namespaces"), [dest.get("namespace")]),
        ]
        hits = [any(fnmatchcase(v, str(g)) for g in globs for v in values if v) for globs, values in tests if globs]
        if not hits:
            return False
        return all(hits) if self.raw.get("andOperator") else any(hits)

    def _day_matches(self, day):
        (_, _), (_, _), (dom, any_dom), (month, _), (dow, any_dow) = self.cron
        if day.month not in month:
            return False
        in_dom, in_dow = day.day in dom, day.isoweekday() % 7 in dow
        return in_dom and in_dow if any_dom or any_dow else in_dom or in_dow

    def spans(self, start, end):
        """(from, to) of every occurrence that touches start..end, in UTC."""
        minutes, hours = self.cron[0][0], self.cron[1][0]
        day = (start - self.duration).astimezone(self.zone).date() - timedelta(days=1)
        last = end.astimezone(self.zone).date() + timedelta(days=1)
        out = []
        while day <= last:
            if self._day_matches(day):
                for h in sorted(hours):
                    for m in sorted(minutes):
                        t = datetime(day.year, day.month, day.day, h, m, tzinfo=self.zone).astimezone(UTC)
                        if t < end and t + self.duration > start:
                            out.append((t, t + self.duration))
            day += timedelta(days=1)
        return out


class Gate:
    """Answers `may this app sync now` over one simulated day."""

    def __init__(self, windows, start, horizon):
        self.start = start
        end = start + timedelta(seconds=horizon)
        self.windows = [(w, [(self._s(a), self._s(b)) for a, b in w.spans(start, end)]) for w in windows]

    def _s(self, t):
        return int((t - self.start).total_seconds())

    def _active(self, t):
        return [w for w, spans in self.windows if any(a <= t < b for a, b in spans)]

    def allows(self, t, manual=False):
        active = self._active(t)
        denies = [w for w in active if w.kind == "deny"]
        if denies:
            return manual and all(w.manual for w in denies)
        if any(w.kind == "allow" for w in active):
            return True
        idle = [w for w, _ in self.windows if w.kind == "allow"]
        return not idle or manual and all(w.manual for w in idle)

    def edges(self):
        """Moments at which automated sync goes from blocked to allowed or back."""
        points = sorted({p for _, spans in self.windows for s in spans for p in s if p > 0})
        return [p for p in points if self.allows(p) != self.allows(p - 1)]
