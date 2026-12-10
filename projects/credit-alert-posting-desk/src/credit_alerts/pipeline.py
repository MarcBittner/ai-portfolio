"""Alert posting pipeline. Each delivery gets exactly one disposition; each fact about a
consumer becomes at most one alert and one notification.

Two posting modes share every step except where the alert key comes from:
- keyed: the alert id is a hash of the fact, so posting is an upsert and a crash between
  posting and acknowledging the event is harmless on retry;
- naive: the alert id is a counter and duplicates are caught only through the ack log, so a
  crash in that window posts the same fact twice. The reconciliation report catches it."""
from __future__ import annotations

import hashlib
import re
from collections import Counter
from datetime import date

from credit_alerts.data import AS_OF, CONSUMERS, SCORE_THRESHOLD, TYPES

FINAL = ("posted", "merged", "redelivery", "suppressed", "held")
_SUFFIX = {"na", "n a", "inc", "llc", "corp"}
_ABBR = {"street": "st", "road": "rd", "avenue": "ave", "apartment": "apt", "suite": "ste"}


class Crash(Exception):
    pass


def normalize(subject: str) -> str:
    words = re.sub(r"[^a-z0-9 ]+", " ", subject.lower()).split()
    words = [_ABBR.get(w, w) for w in words]
    while words and words[-1] in _SUFFIX:
        words.pop()
    if len(words) >= 2 and " ".join(words[-2:]) in _SUFFIX:
        words = words[:-2]
    return " ".join(words)


def fingerprint(ev: dict) -> str:
    return "|".join((ev["consumer"], ev["type"], normalize(ev["subject"]), ev["reported_on"]))


def alert_key(fp: str) -> str:
    return "AL-" + hashlib.sha256(fp.encode()).hexdigest()[:8]


def invalid(ev: dict) -> str | None:
    if ev["consumer"] not in CONSUMERS:
        return f"unknown consumer {ev['consumer']}: no enrolment to post to"
    if ev["type"] not in TYPES:
        return f"unknown alert type {ev['type']}"
    if not normalize(ev["subject"] or ""):
        return "no creditor or subject on the event"
    try:
        d = date.fromisoformat(ev["reported_on"])
    except (TypeError, ValueError):
        return "reported date is not a date"
    if d > date.fromisoformat(AS_OF):
        return f"reported {ev['reported_on']}, after today ({AS_OF})"
    return None


class Pipeline:
    def __init__(self, mode: str = "keyed"):
        if mode not in ("keyed", "naive"):
            raise ValueError(mode)
        self.mode = mode
        self.deliveries: list[dict] = []
        self.acks: dict[str, dict] = {}
        self.fp_index: dict[str, str] = {}
        self.alerts: dict[str, dict] = {}
        self.outbox: list[dict] = []
        self.offset = 0
        self.crashed = False

    def _post(self, ev: dict, fp: str) -> tuple[str, bool]:
        if self.mode == "keyed":
            aid = alert_key(fp)
            if aid in self.alerts:
                return aid, False
        else:
            aid = f"AL-{len(self.alerts) + 1:04d}"
        self.alerts[aid] = {"alert_id": aid, "fingerprint": fp, "consumer": ev["consumer"], "type": ev["type"],
                            "subject": ev["subject"], "reported_on": ev["reported_on"],
                            "amount_cents": ev["amount_cents"], "score_delta": ev["score_delta"],
                            "sources": [ev["bureau"]], "events": [ev["event_id"]]}
        self.outbox.append({"alert_id": aid, "consumer": ev["consumer"], "fingerprint": fp})
        return aid, True

    def _decide(self, ev: dict) -> tuple[str, str | None, str]:
        if ev["event_id"] in self.acks:
            return "redelivery", self.acks[ev["event_id"]].get("alert_id"), "event id already processed"
        why = invalid(ev)
        if why:
            return "held", None, why
        if ev["type"] == "score_change" and abs(ev["score_delta"] or 0) < SCORE_THRESHOLD:
            return "suppressed", None, f"score moved {ev['score_delta']}, under the {SCORE_THRESHOLD}-point threshold"
        fp = fingerprint(ev)
        known = self.fp_index.get(fp) or (alert_key(fp) if self.mode == "keyed" and alert_key(fp) in self.alerts else None)
        if known and ev["event_id"] not in self.alerts[known]["events"]:
            a = self.alerts[known]
            if ev["bureau"] not in a["sources"]:
                a["sources"].append(ev["bureau"])
            a["events"].append(ev["event_id"])
            return "merged", known, f"same fact as {known}, added {ev['bureau']} as a source"
        return "post", None, ""

    def process(self, events: list[dict], start: int = 0, crash_at: int | None = None, label: str = "feed") -> None:
        for i in range(start, len(events)):
            ev = events[i]
            disp, aid, why = self._decide(ev)
            if disp == "post":
                aid, new = self._post(ev, fingerprint(ev))
                disp, why = "posted", ("posted and notified" if new else f"{aid} was already posted before a crash; not posted again")
            if crash_at is not None and i == crash_at:
                self.deliveries.append({"n": len(self.deliveries) + 1, "run": label, "event_id": ev["event_id"],
                                        "bureau": ev["bureau"], "disposition": "interrupted", "alert_id": aid,
                                        "why": "process stopped after posting, before the event was acknowledged"})
                self.offset = i
                self.crashed = True
                raise Crash(ev["event_id"])
            self.deliveries.append({"n": len(self.deliveries) + 1, "run": label, "event_id": ev["event_id"],
                                    "bureau": ev["bureau"], "disposition": disp, "alert_id": aid, "why": why})
            if ev["event_id"] not in self.acks:
                self.acks[ev["event_id"]] = {"disposition": disp, "alert_id": aid}
                if aid and disp == "posted":
                    self.fp_index[self.alerts[aid]["fingerprint"]] = aid
            self.offset = i + 1
        self.crashed = False

    def resume(self, events: list[dict], label: str = "resume") -> None:
        self.process(events, start=self.offset, label=label)


def reconcile(p: Pipeline, received_ids: set[str]) -> dict:
    by_disp = Counter(d["disposition"] for d in p.deliveries)
    by_bureau: dict[str, Counter] = {}
    for d in p.deliveries:
        by_bureau.setdefault(d["bureau"], Counter())[d["disposition"]] += 1
    fps = Counter(a["fingerprint"] for a in p.alerts.values())
    sends = Counter((n["consumer"], n["fingerprint"]) for n in p.outbox)
    per_alert = Counter(n["alert_id"] for n in p.outbox)
    dup_fp = sorted(f for f, c in fps.items() if c > 1)
    dup_send = sorted(f"{c}: {fp.split('|')[1]} {fp.split('|')[2]}" for (c, fp), k in sends.items() if k > 1)
    interrupted = {d["event_id"] for d in p.deliveries if d["disposition"] == "interrupted"}
    unresolved = sorted(e for e in received_ids if e not in p.acks)
    orphan_src = sorted(e for a in p.alerts.values() for e in a["events"] if e not in p.acks and not p.crashed)
    checks = [
        {"id": "every_delivery_once", "ok": sum(by_disp.values()) == len(p.deliveries),
         "detail": f"{len(p.deliveries)} deliveries, {sum(by_disp.values())} dispositions"},
        {"id": "every_event_resolved", "ok": not unresolved,
         "detail": "every event id has a final disposition" if not unresolved else f"no final disposition: {', '.join(unresolved)}"},
        {"id": "one_alert_per_fact", "ok": not dup_fp,
         "detail": "no fact has two alerts" if not dup_fp else f"{len(dup_fp)} fact(s) posted more than once"},
        {"id": "one_notice_per_fact", "ok": not dup_send and all(per_alert[a] == 1 for a in p.alerts),
         "detail": "each consumer told once per fact" if not dup_send else f"told twice: {'; '.join(dup_send)}"},
        {"id": "alerts_trace_to_events", "ok": not orphan_src,
         "detail": "every alert source is an acknowledged event" if not orphan_src else f"unacknowledged sources: {', '.join(orphan_src)}"},
    ]
    return {"mode": p.mode, "deliveries": len(p.deliveries), "distinct_events": len(received_ids),
            "by_disposition": {k: by_disp.get(k, 0) for k in (*FINAL, "interrupted")},
            "by_bureau": {b: dict(c) for b, c in sorted(by_bureau.items())},
            "alerts": len(p.alerts), "notifications": len(p.outbox), "interrupted_events": sorted(interrupted),
            "checks": checks, "ok": all(c["ok"] for c in checks)}
