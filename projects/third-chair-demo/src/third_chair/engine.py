from __future__ import annotations

import json
import sqlite3
import threading
from datetime import date, timedelta

from . import seed as S
from .match import CPM_USD, LICENCE_RATE, MATCH_THRESHOLD, Catalogue, classify, narrate
from .sources import SchemaDrift, drift, normalise, propose_mapping, to_raw

PAGE = 20
CONSUMER_RATE = 15
LATE_WITHHELD = 4
WINDOW = 60
STAGES = ["Monitor", "Enforce", "License"]
FAULTS = {
    "storm": "429 storm",
    "schema": "schema change",
    "outage": "outage",
    "dup": "duplicate delivery",
    "late": "late event",
}
SCENARIO = [("clipstream", "storm", 2), ("adshelf", "schema", 1), ("vendorpulse", "outage", 2),
            ("clipstream", "dup", 5), ("adshelf", "late", 3)]
PRICING = {  # invented
    "clipstream": {"req": 0.012, "rec": 0.0, "limit": 30, "via": "rotating proxy pool"},
    "adshelf": {"req": 0.0, "rec": 0.00005, "limit": 12, "via": "public ad-library API"},
    "vendorpulse": {"req": 0.0, "rec": 0.0035, "limit": 40, "via": "paid data vendor"},
}
SCHEMA = """
CREATE TABLE posts(source TEXT, post_id TEXT, account TEXT, text TEXT, audio_title TEXT, posted_at TEXT, day INT,
  cta TEXT, paid INT, impressions INT, ingested_clock INT, status TEXT DEFAULT 'queued',
  track_id TEXT, match_conf REAL, match_how TEXT, kind TEXT, kind_conf REAL, signals TEXT, spend REAL DEFAULT 0,
  unlicensed INT DEFAULT 0, narration TEXT, PRIMARY KEY(source, post_id));
CREATE TABLE dlq(id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT, post_id TEXT, reason TEXT, payload TEXT,
  clock INT, resolved INT DEFAULT 0);
CREATE TABLE cases(id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT, post_id TEXT UNIQUE, track_id TEXT, stage TEXT,
  est_fee REAL, opened_clock INT, history TEXT);
"""


class Engine:
    def __init__(self):
        self.lock = threading.RLock()
        self.reset()

    def reset(self):
        with self.lock:
            data = S.build()
            self.tracks = data["tracks"]
            self.truth = data["posts"]
            self.cat = Catalogue(self.tracks)
            self.db = sqlite3.connect(":memory:", check_same_thread=False)
            self.db.row_factory = sqlite3.Row
            self.db.executescript(SCHEMA)
            self.clock = 0
            self.events: list[dict] = []
            self.src = {s: self._new_source(s) for s in S.SOURCE_SPLIT}

    def _new_source(self, s: str) -> dict:
        return {"cursor": 0, "status": "idle", "backoff_until": 0, "breaker_until": 0, "consec": 0, "attempts": [],
                "n429": 0, "n5xx": 0, "retries": 0, "fetched": 0, "deduped": 0, "queued": 0, "recovered": 0,
                "dlq_total": 0, "billed_req": 0, "billed_rec": 0, "faults": [], "aliases": {}, "withheld": set(),
                "backoff_s": 0, "done": False, "pages": 0}

    def _log(self, source: str, msg: str):
        self.events.append({"clock": self.clock, "source": source, "msg": msg})
        del self.events[:-60]

    def arm(self, source: str, kind: str, at_page: int | None = None) -> dict:
        if source not in self.src or kind not in FAULTS:
            raise KeyError(f"{source}/{kind}")
        with self.lock:
            st = self.src[source]
            page = st["cursor"] // PAGE if at_page is None else at_page
            remaining = {"storm": 4, "outage": 5, "schema": 2}.get(kind, 1)
            st["faults"].append({"kind": kind, "at_page": page, "remaining": remaining})
            self._log(source, f"fault armed: {FAULTS[kind]} at page {page}")
            return {"source": source, "kind": kind, "at_page": page}

    def scenario(self):
        with self.lock:
            return [self.arm(s, k, p) for s, k, p in SCENARIO]

    def _fault(self, st: dict, page: int) -> dict | None:
        for f in st["faults"]:
            if f["remaining"] > 0 and f["at_page"] <= page:
                return f
        return None

    def tick(self, n: int = 1):
        with self.lock:
            for _ in range(n):
                self.clock += 1
                for s in self.src:
                    self._step_source(s)
                self._consume()
            return self.clock

    def run(self, max_ticks: int = 600) -> int:
        with self.lock:
            for _ in range(max_ticks):
                if self.finished():
                    break
                self.tick()
            return self.clock

    def drain(self):
        with self.lock:
            while self._queue_depth():
                self._consume()

    def finished(self) -> bool:
        return all(st["done"] for st in self.src.values()) and self._queue_depth() == 0

    def _step_source(self, s: str):
        st = self.src[s]
        if st["done"]:
            return
        if self.clock < st["breaker_until"]:
            st["status"] = "breaker open"
            return
        if self.clock < st["backoff_until"]:
            st["status"] = "backing off"
            return
        rows = self.truth[s]
        page = st["cursor"] // PAGE
        price = PRICING[s]
        st["attempts"] = [c for c in st["attempts"] if c > self.clock - WINDOW] + [self.clock]
        st["billed_req"] += 1
        f = self._fault(st, page)
        if f and f["kind"] == "storm":
            f["remaining"] -= 1
            st["n429"] += 1
            st["retries"] += 1
            st["consec"] += 1
            st["backoff_s"] = 2 ** min(st["consec"], 4)
            st["backoff_until"] = self.clock + st["backoff_s"]
            st["status"] = "backing off"
            self._log(s, f"429 on page {page}; retry in {st['backoff_s']}s (exponential backoff)")
            return
        if f and f["kind"] == "outage":
            f["remaining"] -= 1
            st["n5xx"] += 1
            st["retries"] += 1
            st["consec"] += 1
            self._log(s, f"503 on page {page} (consecutive failures {st['consec']})")
            if st["consec"] >= 3:
                st["breaker_until"] = self.clock + 6
                st["consec"] = 0
                st["status"] = "breaker open"
                self._log(s, "circuit breaker open for 6s; cursor held, nothing skipped")
            else:
                st["backoff_until"] = self.clock + 2 ** st["consec"]
                st["status"] = "backing off"
            return
        st["consec"] = 0
        st["status"] = "ok"
        batch = rows[st["cursor"]:st["cursor"] + PAGE]
        sent = list(batch)
        raws = [to_raw(s, p) for p in sent]
        if f and f["kind"] == "late":
            f["remaining"] = 0
            held = sent[-LATE_WITHHELD:]
            raws = raws[:-LATE_WITHHELD]
            st["withheld"].update(p["post_id"] for p in held)
            self._log(s, f"late event: {len(held)} posts on page {page} not delivered; cursor moved on")
        if f and f["kind"] == "schema":
            f["remaining"] -= 1
            raws = [drift(s, r) for r in raws]
            self._log(s, f"schema change on page {page}: field renamed upstream")
        deliveries = raws * 2 if f and f["kind"] == "dup" else raws
        if f and f["kind"] == "dup":
            f["remaining"] = 0
            self._log(s, f"duplicate delivery: page {page} sent twice ({len(raws)} posts repeated)")
        for raw in deliveries:
            self._ingest(s, raw)
        st["billed_rec"] += len(deliveries)
        st["pages"] += 1
        st["cursor"] += PAGE
        if st["cursor"] >= len(rows):
            st["done"] = True
            st["status"] = "done"

    def _ingest(self, s: str, raw: dict, recovered: bool = False) -> str:
        st = self.src[s]
        if not recovered:
            st["fetched"] += 1
        try:
            p = normalise(s, raw, st["aliases"])
        except SchemaDrift as e:
            pid = raw.get("id") or raw.get("ad_id") or raw.get("uid") or "?"
            self.db.execute("INSERT INTO dlq(source, post_id, reason, payload, clock) VALUES (?,?,?,?,?)",
                            (s, pid, str(e), json.dumps(raw), self.clock))
            st["dlq_total"] += 1
            return "dlq"
        day = (date.fromisoformat(p["posted_at"][:10]) - S.START).days
        cur = self.db.execute(
            "INSERT OR IGNORE INTO posts(source, post_id, account, text, audio_title, posted_at, day, cta, paid, "
            "impressions, ingested_clock) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (s, p["post_id"], p["account"], p["text"], p["audio_title"], p["posted_at"], day, p["cta"],
             int(p["paid"]), p["impressions"], self.clock))
        if cur.rowcount == 0:
            st["deduped"] += 1
            return "dup"
        st["queued"] += 1
        st["withheld"].discard(p["post_id"])
        return "queued"

    def _queue_depth(self) -> int:
        return self.db.execute("SELECT COUNT(*) FROM posts WHERE status='queued'").fetchone()[0]

    def _consume(self):
        rows = self.db.execute("SELECT * FROM posts WHERE status='queued' ORDER BY ingested_clock, post_id LIMIT ?",
                               (CONSUMER_RATE,)).fetchall()
        for r in rows:
            tid, mconf, how = self.cat.match(r["audio_title"], r["text"])
            track = self.cat.tracks.get(tid) if tid else None
            p = {"paid": bool(r["paid"]), "text": r["text"], "cta": r["cta"], "account": r["account"]}
            kind, kconf, sig = classify(r["source"], p)
            spend = round(r["impressions"] / 1000 * CPM_USD, 2) if kind == "ad" else 0.0
            matched = bool(track) and mconf >= MATCH_THRESHOLD
            unlicensed = int(matched and kind == "ad" and r["account"] not in track["licensed_accounts"])
            text = narrate(p, track if matched else None, how, mconf, kind, kconf, sig, bool(unlicensed), spend)
            self.db.execute(
                "UPDATE posts SET status='processed', track_id=?, match_conf=?, match_how=?, kind=?, kind_conf=?, "
                "signals=?, spend=?, unlicensed=?, narration=? WHERE source=? AND post_id=?",
                (tid if matched else None, mconf, how, kind, kconf, json.dumps(sig), spend, unlicensed, text,
                 r["source"], r["post_id"]))
            if unlicensed:
                self.db.execute(
                    "INSERT OR IGNORE INTO cases(source, post_id, track_id, stage, est_fee, opened_clock, history) "
                    "VALUES (?,?,?,?,?,?,?)",
                    (r["source"], r["post_id"], tid, "Monitor", round(spend * LICENCE_RATE, 2), self.clock,
                     json.dumps([{"clock": self.clock, "stage": "Monitor", "note": "case opened by intake rule"}])))

    def counters(self, s: str) -> dict:
        st = self.src[s]
        dlq_open = self.db.execute("SELECT COUNT(*) FROM dlq WHERE source=? AND resolved=0", (s,)).fetchone()[0]
        pr = PRICING[s]
        cost = st["billed_req"] * pr["req"] + st["billed_rec"] * pr["rec"]
        return {
            "id": s, "name": S.SOURCE_NAMES[s], "via": pr["via"], "status": st["status"], "pages": st["pages"],
            "total": len(self.truth[s]), "cursor": min(st["cursor"], len(self.truth[s])),
            "rate_limit": pr["limit"], "rate_used": len([c for c in st["attempts"] if c > self.clock - WINDOW]),
            "n429": st["n429"], "n5xx": st["n5xx"], "retries": st["retries"], "backoff_s": st["backoff_s"],
            "fetched": st["fetched"], "deduped": st["deduped"], "queued": st["queued"], "recovered": st["recovered"],
            "dead_lettered": dlq_open, "withheld": len(st["withheld"]),
            "invariant_ok": st["fetched"] == st["queued"] + st["deduped"] + dlq_open,
            "cost_usd": round(cost, 4),
            "cost_per_1k": round(cost / st["queued"] * 1000, 2) if st["queued"] else None,
            "armed": [{"kind": f["kind"], "at_page": f["at_page"]} for f in st["faults"] if f["remaining"] > 0],
        }

    def state(self) -> dict:
        with self.lock:
            sources = [self.counters(s) for s in self.src]
            tot = {k: sum(x[k] for x in sources) for k in ("fetched", "deduped", "queued", "dead_lettered", "total")}
            return {"clock": self.clock, "sources": sources, "totals": tot, "queue_depth": self._queue_depth(),
                    "finished": self.finished(), "events": self.events[-25:][::-1],
                    "invariant_ok": all(x["invariant_ok"] for x in sources), "catalogue_size": len(self.tracks)}

    def queue(self, kind: str | None = None, unlicensed: bool = False, source: str | None = None, limit: int = 60):
        with self.lock:
            q = "SELECT * FROM posts WHERE status='processed'"
            args: list = []
            if kind:
                q += " AND kind=?"
                args.append(kind)
            if unlicensed:
                q += " AND unlicensed=1"
            if source:
                q += " AND source=?"
                args.append(source)
            total = self.db.execute(q.replace("SELECT *", "SELECT COUNT(*)"), args).fetchone()[0]
            rows = self.db.execute(q + " ORDER BY ingested_clock DESC, post_id DESC LIMIT ?", args + [limit]).fetchall()
            out = []
            for r in rows:
                t = self.cat.tracks.get(r["track_id"]) if r["track_id"] else None
                out.append({**{k: r[k] for k in ("source", "post_id", "account", "text", "audio_title", "posted_at",
                                                 "match_conf", "match_how", "kind", "kind_conf", "spend", "narration")},
                            "unlicensed": bool(r["unlicensed"]), "signals": json.loads(r["signals"]),
                            "track": t["title"] if t else None, "artist": t["artist"] if t else None})
            return {"total": total, "rows": out, "pending": self._queue_depth()}

    def dlq(self) -> list[dict]:
        with self.lock:
            rows = self.db.execute("SELECT * FROM dlq ORDER BY id").fetchall()
            return [{"id": r["id"], "source": r["source"], "post_id": r["post_id"], "reason": r["reason"],
                     "resolved": bool(r["resolved"]), "payload": json.loads(r["payload"])} for r in rows]

    def replay_dlq(self, source: str | None = None, apply: bool = True) -> dict:
        with self.lock:
            out = {}
            for s in [source] if source else list(self.src):
                rows = self.db.execute("SELECT * FROM dlq WHERE source=? AND resolved=0", (s,)).fetchall()
                if not rows:
                    continue
                payloads = [json.loads(r["payload"]) for r in rows]
                prop = propose_mapping(s, payloads)
                out[s] = {**prop, "replayed": 0}
                if prop["verified"] and apply:
                    self.src[s]["aliases"].update(prop["mapping"])
                    for r, pl in zip(rows, payloads, strict=True):
                        self._ingest(s, pl, recovered=True)
                        self.db.execute("UPDATE dlq SET resolved=1 WHERE id=?", (r["id"],))
                        self.src[s]["recovered"] += 1
                        out[s]["replayed"] += 1
                    self._log(s, f"dead letters replayed with verified mapping {prop['mapping']}")
            return out

    def recon(self) -> dict:
        with self.lock:
            rows = []
            for s, st in self.src.items():
                have = {r["post_id"]: r for r in self.db.execute("SELECT post_id, status, unlicensed FROM posts WHERE source=?", (s,))}
                dl = {r["post_id"] for r in self.db.execute("SELECT post_id FROM dlq WHERE source=? AND resolved=0", (s,))}
                cases = {r["post_id"] for r in self.db.execute("SELECT post_id FROM cases WHERE source=?", (s,))}
                for d in range(S.DAYS):
                    mf = [p for p in self.truth[s] if p["day"] == d]
                    ids = [p["post_id"] for p in mf]
                    idx = {p["post_id"]: i for i, p in enumerate(self.truth[s])}
                    ingested = sum(1 for i in ids if i in have)
                    in_dlq = sum(1 for i in ids if i in dl)
                    missing = [i for i in ids if i not in have and i not in dl]
                    gap = [i for i in missing if idx[i] < st["cursor"]]
                    gap_dl = in_dlq
                    pending = len(missing) - len(gap)
                    unl = sum(1 for i in ids if i in have and have[i]["unlicensed"])
                    ncase = sum(1 for i in ids if i in cases)
                    state = "ok" if not gap and not gap_dl and not pending else ("gap" if gap or gap_dl else "pending")
                    rows.append({"source": s, "day": d, "date": (S.START + timedelta(days=d)).isoformat(),
                                 "source_total": len(ids), "ingested": ingested, "dead_lettered": in_dlq,
                                 "missing": len(gap), "pending": pending, "unlicensed_ads": unl, "cases": ncase,
                                 "state": state, "cases_match": unl == ncase})
            tot = {k: sum(r[k] for r in rows) for k in ("source_total", "ingested", "dead_lettered", "missing", "pending",
                                                         "unlicensed_ads", "cases")}
            return {"rows": rows, "totals": tot, "balanced": tot["source_total"] == tot["ingested"]
                    and tot["unlicensed_ads"] == tot["cases"] and self._queue_depth() == 0}

    def repair(self, source: str | None = None, day: int | None = None) -> dict:
        with self.lock:
            fixed = {"refetched": 0, "replayed": 0}
            for s, st in self.src.items():
                if source and s != source:
                    continue
                if self.db.execute("SELECT 1 FROM dlq WHERE source=? AND resolved=0", (s,)).fetchone():
                    rep = self.replay_dlq(s)
                    fixed["replayed"] += rep.get(s, {}).get("replayed", 0)
                have = {r[0] for r in self.db.execute("SELECT post_id FROM posts WHERE source=?", (s,))}
                miss = [p for i, p in enumerate(self.truth[s])
                        if p["post_id"] not in have and i < st["cursor"] and (day is None or p["day"] == day)]
                if miss:
                    st["billed_req"] += -(-len(miss) // PAGE)
                    st["billed_rec"] += len(miss)
                for p in miss:
                    self._ingest(s, to_raw(s, p))
                    fixed["refetched"] += 1
                if miss:
                    self._log(s, f"repair: re-pulled {len(miss)} missing posts by id (idempotent insert)")
            return fixed

    def cases(self) -> list[dict]:
        with self.lock:
            rows = self.db.execute(
                "SELECT c.*, p.account, p.text, p.audio_title, p.posted_at, p.spend, p.narration, p.match_conf, "
                "p.kind_conf, p.signals, p.impressions FROM cases c JOIN posts p ON p.source=c.source AND p.post_id=c.post_id "
                "ORDER BY c.id").fetchall()
            return [self._case(r) for r in rows]

    def _case(self, r) -> dict:
        t = self.cat.tracks[r["track_id"]]
        return {"id": r["id"], "source": r["source"], "post_id": r["post_id"], "stage": r["stage"],
                "track": t["title"], "artist": t["artist"], "label": t["label"], "est_fee": r["est_fee"],
                "account": r["account"], "spend": r["spend"], "history": json.loads(r["history"]),
                "evidence": {"post_snapshot": r["text"], "audio_title": r["audio_title"], "posted_at": r["posted_at"],
                             "account": r["account"], "impressions": r["impressions"],
                             "url": f"https://{r['source']}.example/p/{r['post_id']}", "match_conf": r["match_conf"],
                             "ad_conf": r["kind_conf"], "signals": json.loads(r["signals"]),
                             "narration": r["narration"]}}

    def advance(self, case_id: int) -> dict:
        with self.lock:
            r = self.db.execute("SELECT * FROM cases WHERE id=?", (case_id,)).fetchone()
            if not r:
                raise KeyError(case_id)
            i = STAGES.index(r["stage"])
            if i + 1 >= len(STAGES):
                raise ValueError("case already at License")
            nxt = STAGES[i + 1]
            note = {"Enforce": "notice sent to advertiser (synthetic)",
                    "License": "licence offer issued at estimated fee (synthetic)"}[nxt]
            hist = json.loads(r["history"]) + [{"clock": self.clock, "stage": nxt, "note": note}]
            self.db.execute("UPDATE cases SET stage=?, history=? WHERE id=?", (nxt, json.dumps(hist), case_id))
            return next(c for c in self.cases() if c["id"] == case_id)

    def vendors(self) -> dict:
        with self.lock:
            st = self.state()
            posts = max(st["totals"]["queued"], 1)
            reqs = sum(s["billed_req"] for s in self.src.values())
            pages = sum(s["pages"] for s in self.src.values())
            overhead = reqs / pages if pages else 1.0
            monthly = 30_000_000
            options = [
                {"id": "build", "name": "Build: own crawlers + RotaGate proxies", "per_req": 0.012, "per_1k_records": 0.0,
                 "eng_month": 9000, "note": "pays for every retry and 429; needs on-call"},
                {"id": "buy", "name": "Buy: ClearFeed managed feed", "per_req": 0.0, "per_1k_records": 3.5, "eng_month": 1500,
                 "note": "pays per delivered record, duplicates included"},
            ]
            for o in options:
                per_k = (1000 / PAGE) * overhead * o["per_req"] + o["per_1k_records"]
                o["cost_per_1k"] = round(per_k, 2)
                o["monthly_30m"] = round(per_k * monthly / 1000 + o["eng_month"])
            return {"label": "All prices invented for this demo.", "observed_request_overhead": round(overhead, 2),
                    "posts_observed": posts, "options": options, "monthly_posts": monthly}


ENGINE = Engine()
