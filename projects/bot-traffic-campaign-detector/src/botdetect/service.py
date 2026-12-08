"""Pipeline state for both campaigns: detection result, cluster profiles, analyst labels, proposals and the audit trail."""

import statistics
import threading
import time
from collections import defaultdict

from botdetect import detect
from botdetect.gen import ABUSIVE, LEGIT_AUTOMATION
from botdetect.store import Traffic

_lock = threading.RLock()
_camps: dict[int, "Campaign"] = {}
_clf: list[detect.Classifier] = []
STARTED = time.time()
LABELS: dict[tuple[int, str], str] = {}
PROPOSALS: dict[str, dict] = {}
AUDIT: list[dict] = []
FLAGGED = ("coordinated", "scraper_suspect", "model_suspect")


def log(event: str, **kw) -> None:
    AUDIT.insert(0, {"at": time.strftime("%H:%M:%S", time.gmtime()), "event": event, **kw})
    del AUDIT[200:]


def classifier() -> detect.Classifier:
    with _lock:
        if not _clf:
            _clf.append(detect.Classifier.fit(detect.labelled_sample(campaign(1).traffic.rows)[0]))
        return _clf[0]


class Campaign:
    def __init__(self, n: int):
        self.n = n
        self.traffic = Traffic(n)
        self.result: detect.Result | None = None
        self.incident: dict[str, set[str]] = defaultdict(set)

    def run(self) -> detect.Result:
        if self.result is None:
            self.result = detect.run(self.traffic, classifier())
            for a, b, k in self.result.edges:
                self.incident[a].add(k)
                self.incident[b].add(k)
        return self.result


def campaign(n: int) -> Campaign:
    with _lock:
        if n not in _camps:
            _camps[n] = Campaign(n)
        return _camps[n]


def _profile(c: Campaign, cl: dict) -> dict:
    rows = c.traffic.rows
    live = cl["live"] or cl["members"]
    types = cl["edge_types"]
    r = [rows[m] for m in live]
    signups = [x["signup_t"] for x in r if x["signup_t"] >= 0]
    ev = c.traffic.member_evidence(live)
    if cl["benign"]:
        kind = "benign_automation"
    elif "shared_device" in types or "signup_burst" in types:
        kind = "fake_account_wave"
    elif "repeat_download" in types:
        kind = "metric_inflation"
    else:
        kind = "coordinated_activity"
    return {
        "id": cl["id"], "kind": kind, "size": len(cl["members"]), "live": len(cl["live"]), "exempt": len(cl["exempt"]), "benign": cl["benign"],
        "edge_types": types, "confidence": "high" if len(types) >= 2 else "medium",
        "facts": {
            "accounts": len(live), "subnets": ev["subnets"], "median_downloads": statistics.median(x["n_dl"] for x in r),
            "median_likes": statistics.median(x["n_like"] for x in r), "median_account_age_days": round(statistics.median(max(0.0, -x["signup_t"]) / 86400 for x in r), 1),
            "signup_span_min": round((max(signups) - min(signups)) / 60) if len(signups) >= 5 else None,
            "datacenter_share_pct": round(100 * statistics.fmean(x["share_dc"] for x in r)),
            "distinct_devices": len({x["fp"] for x in r}), "top_target_repos": ev["top_target_repos"][:3], "top_user_agents": ev["top_user_agents"][:2],
        },
    }


def scraper_group(c: Campaign) -> dict | None:
    res, rows = c.run(), c.traffic.rows
    ids = sorted(a for a, v in res.verdict.items() if v == "scraper_suspect")
    if not ids:
        return None
    r = [rows[a] for a in ids]
    ev = c.traffic.member_evidence(ids)
    return {
        "id": "S1", "kind": "scraper", "size": len(ids), "live": len(ids), "exempt": 0, "benign": False, "edge_types": {}, "confidence": "medium",
        "members": ids,
        "facts": {
            "accounts": len(ids), "subnets": ev["subnets"], "median_requests": statistics.median(x["n_req"] for x in r),
            "median_sequential_share_pct": round(100 * statistics.median(x["seq"] for x in r)), "median_interactions_pct": round(100 * statistics.median(x["interact"] for x in r)),
            "datacenter_share_pct": round(100 * statistics.fmean(x["share_dc"] for x in r)),
            "claiming_verified_crawler_but_unverified": len([a for a in ids if a in res.spoofed]), "top_user_agents": ev["top_user_agents"][:2],
        },
    }


def model_group(c: Campaign) -> dict | None:
    res, rows = c.run(), c.traffic.rows
    ids = sorted(a for a, v in res.verdict.items() if v == "model_suspect")
    if not ids:
        return None
    r = [rows[a] for a in ids]
    return {
        "id": "M1", "kind": "model_only", "size": len(ids), "live": len(ids), "exempt": 0, "benign": False, "edge_types": {}, "confidence": "low",
        "members": ids,
        "facts": {
            "accounts": len(ids), "median_model_probability": round(statistics.median(res.probs[a] for a in ids), 2),
            "median_account_age_days": round(statistics.median(max(0.0, -x["signup_t"]) / 86400 for x in r), 1),
            "median_likes": statistics.median(x["n_like"] for x in r), "median_downloads": statistics.median(x["n_dl"] for x in r),
            "median_requests": statistics.median(x["n_req"] for x in r),
        },
    }


def cases(n: int) -> list[dict]:
    c = campaign(n)
    res = c.run()
    out = [_profile(c, cl) | {"members": cl["live"] or cl["members"]} for cl in res.clusters]
    out += [g for g in (scraper_group(c), model_group(c)) if g]
    for x in out:
        x["status"] = LABELS.get((n, x["id"]), "open")
    return out


def case(n: int, cid: str) -> dict | None:
    return next((x for x in cases(n) if x["id"] == cid), None)


def summary(n: int) -> dict:
    c = campaign(n)
    res = c.run()
    cs = cases(n)
    suppressed = {m for x in cs if x["status"] == "rejected" for m in x["members"]}
    counts: dict[str, int] = defaultdict(int)
    for a, v in res.verdict.items():
        counts["suppressed" if a in suppressed else v] += 1
    return {
        "campaign": n, "accounts": len(c.traffic.rows), "events": c.traffic.n_events,
        "funnel": {
            "accounts": len(c.traffic.rows), "anomalous": sum(1 for s in res.scores.values() if s >= detect.ANOMALY_THRESHOLD),
            "exempt": len(res.exempt), "spoofed_crawler_claims": len(res.spoofed),
            "flagged": sum(counts[k] for k in FLAGGED),
        },
        "cases": [{k: v for k, v in x.items() if k != "members"} for x in cs],
        "anomalous_but_exempt": sorted(a for a in res.exempt if res.scores[a] >= detect.ANOMALY_THRESHOLD)[:5],
    }


def truth_counts(n: int) -> dict[str, dict]:
    c = campaign(n)
    res = c.run()
    tab: dict[str, dict] = {}
    for a, r in c.traffic.rows.items():
        t = tab.setdefault(r["truth"], {"n": 0, "flagged": 0})
        t["n"] += 1
        t["flagged"] += res.verdict[a] in FLAGGED
    return tab


def classes() -> tuple[tuple[str, ...], tuple[str, ...]]:
    return ABUSIVE, LEGIT_AUTOMATION
