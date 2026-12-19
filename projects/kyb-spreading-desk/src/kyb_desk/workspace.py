"""One private workspace per visitor: an in-memory SQLite database, the workflow settings and the pipeline that runs a case."""

from __future__ import annotations

import copy
import difflib
import hashlib
import hmac
import json
import sqlite3
import threading
import time
import zlib
from datetime import UTC, date, datetime

from . import extract, llm
from .chart import ACCOUNTS, SECTION_ACCOUNTS, keyword_hint, norm
from .synth import APPLICANTS, REGISTRY, WATCHLIST, applicant_text

TODAY = date(2026, 12, 19)
WEBHOOK_SECRET = "whsec_synthetic_demo_secret"
DEMO_KEY = "kyb_demo_key_synthetic_0000"

TENANTS = {
    "bank": {
        "name": "Cedar Valley Bank", "blurb": "Community bank, commercial underwriting: every step on, strict thresholds.",
        "config": {"steps": {"entity": True, "ownership": True, "screening": True, "spreading": True, "policy": True}, "min_years": 2.0, "min_dscr": 1.25, "max_leverage": 3.0, "screen_threshold": 0.80, "ubo_pct": 25, "auto_findings": 0},
    },
    "fintech": {
        "name": "Northwind Cards", "blurb": "Fintech card program, KYB only: statements are not spread, looser thresholds.",
        "config": {"steps": {"entity": True, "ownership": True, "screening": True, "spreading": False, "policy": True}, "min_years": 1.0, "min_dscr": 1.10, "max_leverage": 4.0, "screen_threshold": 0.88, "ubo_pct": 25, "auto_findings": 0},
    },
}
STEP_NAMES = {"entity": "Entity check", "ownership": "Ownership", "screening": "Screening", "spreading": "Financial spreading", "policy": "Policy"}
VENDOR_BASE_MS = {"registry": 92, "screening": 141}

SCHEMA = """
CREATE TABLE cases(id TEXT PRIMARY KEY, name TEXT, tagline TEXT, applied TEXT, owners TEXT, doc TEXT, source TEXT, created TEXT);
CREATE TABLE analyst(case_id TEXT, kind TEXT, key TEXT, value TEXT, at TEXT, PRIMARY KEY(case_id, kind, key));
CREATE TABLE runs(id INTEGER PRIMARY KEY AUTOINCREMENT, case_id TEXT, tenant TEXT, outcome TEXT, result TEXT, at TEXT);
CREATE TABLE spans(run_id INTEGER, case_id TEXT, step TEXT, kind TEXT, ms REAL, status TEXT, attrs TEXT);
CREATE TABLE lines(run_id INTEGER, case_id TEXT, line_no INTEGER, label TEXT, section TEXT, account TEXT, method TEXT, status TEXT, year INTEGER, amount INTEGER);
CREATE INDEX lines_case_run ON lines(case_id, run_id, account, year);
CREATE INDEX spans_step ON spans(step, ms);
CREATE TABLE audit(id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, case_id TEXT, actor TEXT, action TEXT, detail TEXT);
CREATE TABLE deliveries(id INTEGER PRIMARY KEY AUTOINCREMENT, delivery TEXT, case_id TEXT, event TEXT, attempt INTEGER, code INTEGER, sig_ok INTEGER, backoff_s INTEGER, at TEXT, note TEXT, body TEXT);
CREATE TABLE idem(key TEXT PRIMARY KEY, body_hash TEXT, response TEXT);
CREATE TABLE model_calls(id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT, purpose TEXT, ms INTEGER, ok INTEGER, accepted INTEGER, tokens_in INTEGER, tokens_out INTEGER, note TEXT);
CREATE TABLE memos(case_id TEXT PRIMARY KEY, source TEXT, text TEXT, grounded INTEGER, note TEXT);
"""


def now() -> str:
    return datetime.now(UTC).strftime("%H:%M:%S")


def jitter(case_id: str, step: str, mod: int = 60) -> int:
    return zlib.crc32(f"{case_id}:{step}".encode()) % mod


def name_score(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()


class Workspace:
    def __init__(self, sid: str):
        self.sid = sid
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        self.db.executescript(SCHEMA)
        self.tenant = "bank"
        self.configs = {k: copy.deepcopy(v["config"]) for k, v in TENANTS.items()}
        self.chaos = {"registry": "ok", "screening": "ok"}
        self.breaker: dict[str, int] = {}
        self.sink_mode = "ok"
        self.touched = time.time()
        for a in APPLICANTS:
            self.add_case(a, "seed")
        for a in APPLICANTS:
            self.run_case(a["id"], "seed")

    # ---------- storage helpers ----------
    def q(self, sql: str, args: tuple = ()) -> list[sqlite3.Row]:
        with self.lock:
            return self.db.execute(sql, args).fetchall()

    def x(self, sql: str, args: tuple = ()) -> int:
        with self.lock:
            cur = self.db.execute(sql, args)
            self.db.commit()
            return cur.lastrowid or 0

    def audit(self, case_id: str, actor: str, action: str, detail: str = "") -> None:
        self.x("INSERT INTO audit(at,case_id,actor,action,detail) VALUES(?,?,?,?,?)", (now(), case_id, actor, action, detail))

    def add_case(self, a: dict, source: str, doc: str | None = None) -> None:
        text = doc if doc is not None else applicant_text(a)[0]
        self.x("INSERT OR REPLACE INTO cases VALUES(?,?,?,?,?,?,?,?)", (a["id"], a["name"], a["tagline"], json.dumps(a["applied"]), json.dumps(a["owners"]), text, source, now()))
        self.audit(a["id"], "system" if source == "seed" else "api", "case.created", f"source={source}")

    def analyst_map(self, case_id: str, kind: str) -> dict[str, dict]:
        return {r["key"]: json.loads(r["value"]) for r in self.q("SELECT key,value FROM analyst WHERE case_id=? AND kind=?", (case_id, kind))}

    def set_analyst(self, case_id: str, kind: str, key: str, value: dict) -> None:
        self.x("INSERT OR REPLACE INTO analyst VALUES(?,?,?,?,?)", (case_id, kind, key, json.dumps(value), now()))

    def cfg(self) -> dict:
        return self.configs[self.tenant]

    # ---------- vendors ----------
    def vendor_call(self, vendor: str, case_id: str, spans: list, fn):
        """Call a vendor adapter with up to three attempts and a circuit breaker. Vendor latency is simulated and labelled so."""
        base = VENDOR_BASE_MS[vendor] + jitter(case_id, vendor)
        if self.breaker.get(vendor, 0) >= 2 and self.chaos[vendor] == "fail":
            spans.append({"step": vendor, "kind": "vendor-simulated", "ms": 1.0, "status": "circuit-open", "attrs": {"attempt": 0, "note": "fast fail, breaker open"}})
            raise RuntimeError("circuit open")
        for attempt in (1, 2, 3):
            if self.chaos[vendor] == "fail":
                spans.append({"step": vendor, "kind": "vendor-simulated", "ms": 800.0, "status": "timeout", "attrs": {"attempt": attempt, "backoff_ms": 200 * 2 ** (attempt - 1) if attempt < 3 else 0}})
                continue
            t0 = time.perf_counter()
            res = fn()
            spans.append({"step": vendor, "kind": "vendor-simulated", "ms": round(base + (time.perf_counter() - t0) * 1000, 1), "status": "ok", "attrs": {"attempt": attempt}})
            self.breaker[vendor] = 0
            return res
        self.breaker[vendor] = self.breaker.get(vendor, 0) + 1
        raise RuntimeError("vendor timed out after 3 attempts")

    # ---------- pipeline ----------
    def run_case(self, case_id: str, why: str = "run") -> dict:
        row = self.q("SELECT * FROM cases WHERE id=?", (case_id,))[0]
        applied, owners, doc_text = json.loads(row["applied"]), json.loads(row["owners"]), row["doc"]
        cfg = self.cfg()
        spans: list[dict] = []
        steps: list[dict] = []
        reasons: list[dict] = []
        t_all = time.perf_counter()

        def timed(step: str, fn):
            t0 = time.perf_counter()
            out = fn()
            spans.append({"step": step, "kind": "compute", "ms": round((time.perf_counter() - t0) * 1000, 2), "status": out["status"], "attrs": {}})
            out["ms"] = spans[-1]["ms"]
            steps.append(out)
            for c in out["checks"]:
                if not c["ok"]:
                    reasons.append({"step": step, "rule": c["rule"], "text": c["detail"], "severity": c.get("severity", out["status"])})
            return out

        def step_def(sid: str, status: str, summary: str, checks: list[dict]) -> dict:
            return {"id": sid, "name": STEP_NAMES[sid], "status": status, "summary": summary, "checks": checks}

        # entity
        reg_rec = None
        if cfg["steps"]["entity"]:
            def entity():
                nonlocal reg_rec
                try:
                    reg_rec = self.vendor_call("registry", case_id, spans, lambda: (REGISTRY.get(applied["name"]) or next((v for k, v in REGISTRY.items() if name_score(k, applied["name"]) >= 0.9), None)))
                except RuntimeError as e:
                    return step_def("entity", "review", "Registry unavailable", [{"rule": "entity.registry", "label": "Registry lookup", "ok": False, "detail": f"Registry lookup failed ({e}); cannot confirm the entity, so a person looks", "severity": "review"}])
                if not reg_rec:
                    return step_def("entity", "fail", "Not found in the registry", [{"rule": "entity.found", "label": "Found in state registry", "ok": False, "detail": "No registry record matches the legal name", "severity": "fail"}])
                r = reg_rec["registry"]
                sc = name_score(r["legal_name"], applied["name"])
                formed = date.fromisoformat(r["formed"])
                yrs = (TODAY - formed).days / 365.25
                checks = [
                    {"rule": "entity.active", "label": "Registry status is Active", "ok": r["status"] == "Active", "detail": f"Registry status is {r['status']}", "severity": "fail"},
                    {"rule": "entity.name", "label": "Legal name matches the application", "ok": sc >= 0.97, "detail": f"Application says '{applied['name']}', registry says '{r['legal_name']}' (similarity {sc:.2f})", "severity": "review"},
                    {"rule": "entity.address", "label": "Address matches", "ok": norm(r["address"]) == norm(applied["address"]), "detail": "Application address differs from the registry", "severity": "review"},
                ]
                st = "fail" if any(not c["ok"] and c["severity"] == "fail" for c in checks) else "review" if any(not c["ok"] for c in checks) else "pass"
                s = step_def("entity", st, f"{r['legal_name']} · {r['state']} · formed {r['formed']} · {yrs:.1f} years", checks)
                s["facts"] = {"formed": r["formed"], "years": round(yrs, 1), "state": r["state"], "agent": r["agent"], "legal_name": r["legal_name"]}
                return s
            timed("entity", entity)

        # ownership
        if cfg["steps"]["ownership"]:
            def ownership():
                total = sum(o["pct"] for o in owners)
                big = [o for o in owners if o["pct"] >= cfg["ubo_pct"]]
                ents = [o for o in big if o["kind"] == "entity"]
                checks = [
                    {"rule": "ownership.sum", "label": "Ownership adds to 100%", "ok": abs(total - 100) <= 1, "detail": f"Stated ownership adds to {total}%", "severity": "review"},
                    {"rule": "ownership.lookthrough", "label": f"Every {cfg['ubo_pct']}%+ owner is a person", "ok": not ents, "detail": "; ".join(f"{o['name']} owns {o['pct']}% and is a company: the people behind it are needed" for o in ents), "severity": "review"},
                ]
                st = "review" if any(not c["ok"] for c in checks) else "pass"
                return step_def("ownership", st, f"{len(owners)} owner{'' if len(owners) == 1 else 's'}, {len(big)} at or above {cfg['ubo_pct']:g}%", checks)
            timed("ownership", ownership)

        # screening
        hits: list[dict] = []
        if cfg["steps"]["screening"]:
            disp = self.analyst_map(case_id, "disp")

            def screening():
                nonlocal hits
                try:
                    found = self.vendor_call("screening", case_id, spans, lambda: [
                        {"owner": o["name"], "pct": o["pct"], "watch_id": w["id"], "watch_name": w["name"], "list": w["list"], "score": round(name_score(o["name"], w["name"]), 3)}
                        for o in owners for w in WATCHLIST if name_score(o["name"], w["name"]) >= cfg["screen_threshold"]])
                except RuntimeError as e:
                    return step_def("screening", "degraded", "Screening vendor unavailable", [{"rule": "screening.available", "label": "Screening completed", "ok": False, "detail": f"Screening did not complete ({e}); the case cannot be cleared without it", "severity": "hold"}])
                for h in found:
                    d = disp.get(f"{h['owner']}|{h['watch_id']}")
                    h["disposition"] = d
                hits = found
                open_hits = [h for h in found if not h["disposition"]]
                confirmed = [h for h in found if h["disposition"] and h["disposition"]["decision"] == "confirmed"]
                checks = [
                    {"rule": "screening.hits", "label": f"No list match at or above {cfg['screen_threshold']:.2f}", "ok": not open_hits, "detail": "; ".join(f"{h['owner']} resembles {h['watch_name']} ({h['list']}) at {h['score']:.2f}" for h in open_hits), "severity": "hold"},
                    {"rule": "screening.confirmed", "label": "No confirmed match", "ok": not confirmed, "detail": "; ".join(f"{h['owner']} confirmed as {h['watch_name']}" for h in confirmed), "severity": "fail"},
                ]
                st = "fail" if confirmed else "hold" if open_hits else "pass"
                return step_def("screening", st, f"{len(owners)} owner{'' if len(owners) == 1 else 's'} screened against {len(WATCHLIST)} list entries · {len(found)} possible match{'' if len(found) == 1 else 'es'}", checks)
            timed("screening", screening)

        # spreading
        spread: dict = {}
        if cfg["steps"]["spreading"]:
            def spreading():
                nonlocal spread
                doc = extract.parse(doc_text)
                maps = {int(k): v["account"] for k, v in self.analyst_map(case_id, "map").items()}
                fixes = {tuple(map(int, k.split(":"))): v["value"] for k, v in self.analyst_map(case_id, "fix").items()}
                mapped = extract.map_lines(doc, maps)
                findings = extract.tie_out(doc, mapped, fixes)
                rat = extract.ratios(doc, mapped, fixes)
                review = [m for m in mapped if m["status"] == "review"]
                for m in mapped:
                    m["hint"] = (lambda h: {"account": h[0], "because": f"label contains '{h[1]}'"} if h else None)(keyword_hint(m["label"], m["section"])) if m["status"] == "review" else None
                spread = {"years": doc.years, "mapped": mapped, "findings": findings, "ratios": rat, "problems": doc.problems, "fixes": {f"{k[0]}:{k[1]}": v for k, v in fixes.items()}}
                checks = [
                    {"rule": "spread.parse", "label": "Every line read", "ok": not doc.problems, "detail": "; ".join(doc.problems), "severity": "review"},
                    {"rule": "spread.tieout", "label": "Every printed total ties to its parts", "ok": len(findings) <= cfg["auto_findings"], "detail": f"{len(findings)} printed total{'' if len(findings) == 1 else 's'} do not tie: " + "; ".join(f"{ACCOUNTS[f['account']]['name']} {f['year']} off by {abs(f['diff']):,}" for f in findings[:4]), "severity": "review"},
                    {"rule": "spread.mapping", "label": "No large line left to a catch-all", "ok": not review, "detail": f"{len(review)} line{'' if len(review) == 1 else 's'} need{'s' if len(review) == 1 else ''} an analyst: " + ", ".join(m["label"] for m in review[:3]), "severity": "review"},
                ]
                st = "review" if any(not c["ok"] for c in checks) else "pass"
                n_items = len(mapped)
                auto = sum(1 for m in mapped if m["status"] in ("auto", "accepted"))
                return step_def("spreading", st, f"{n_items} lines across {len(doc.years)} years · {auto} mapped automatically · {len(findings)} tie-out finding{'' if len(findings) == 1 else 's'}", checks)
            timed("spreading", spreading)

        # policy
        if cfg["steps"]["policy"]:
            def policy():
                checks = []
                yrs = (reg_rec and (TODAY - date.fromisoformat(reg_rec["registry"]["formed"])).days / 365.25) or None
                if yrs is not None:
                    checks.append({"rule": "policy.years", "label": f"At least {cfg['min_years']:g} years in business", "ok": yrs >= cfg["min_years"], "detail": f"{yrs:.1f} years in business; policy needs {cfg['min_years']:g}", "severity": "review", "value": round(yrs, 1), "limit": cfg["min_years"]})
                if spread:
                    latest = next((spread["ratios"][y] for y in reversed(spread["years"]) if spread["ratios"][y].get("dscr") is not None or spread["ratios"][y].get("revenue")), None)
                    if latest:
                        d, lev = latest.get("dscr"), latest.get("leverage")
                        checks.append({"rule": "policy.dscr", "label": f"Debt service coverage at least {cfg['min_dscr']:.2f}x", "ok": d is not None and d >= cfg["min_dscr"], "detail": f"Coverage is {d:.2f}x; policy needs {cfg['min_dscr']:.2f}x" if d is not None else "Coverage cannot be computed", "severity": "review", "value": round(d, 2) if d is not None else None, "limit": cfg["min_dscr"]})
                        checks.append({"rule": "policy.leverage", "label": f"Liabilities to equity at most {cfg['max_leverage']:.1f}x", "ok": lev is not None and lev <= cfg["max_leverage"], "detail": f"Liabilities are {lev:.2f}x equity; policy allows {cfg['max_leverage']:.1f}x" if lev is not None else "Equity is zero or negative", "severity": "review", "value": round(lev, 2) if lev is not None else None, "limit": cfg["max_leverage"]})
                st = "review" if any(not c["ok"] for c in checks) else "pass"
                return step_def("policy", st, f"{len(checks)} policy checks", checks)
            timed("policy", policy)

        statuses = [s["status"] for s in steps]
        outcome = "reject" if "fail" in statuses else "hold" if ("hold" in statuses or "degraded" in statuses) else "refer" if "review" in statuses else "cleared"
        human = self.analyst_map(case_id, "decision").get("final")
        result = {"case_id": case_id, "tenant": self.tenant, "outcome": outcome, "steps": steps, "reasons": reasons, "hits": hits, "spread": spread, "human": human, "total_ms": round((time.perf_counter() - t_all) * 1000, 2), "why": why}
        run_id = self.x("INSERT INTO runs(case_id,tenant,outcome,result,at) VALUES(?,?,?,?,?)", (case_id, self.tenant, outcome, json.dumps(result), now()))
        result["run_id"] = run_id
        with self.lock:
            self.db.executemany("INSERT INTO spans VALUES(?,?,?,?,?,?,?)", [(run_id, case_id, s["step"], s["kind"], s["ms"], s["status"], json.dumps(s["attrs"])) for s in spans])
            if spread:
                rows = []
                for m in spread["mapped"]:
                    for i, y in enumerate(spread["years"]):
                        rows.append((run_id, case_id, m["no"], m["label"], m["section"], m["account"], m["method"], m["status"], y, spread["fixes"].get(f"{m['no']}:{y}", m["values"][i])))
                self.db.executemany("INSERT INTO lines VALUES(?,?,?,?,?,?,?,?,?,?)", rows)
            self.db.commit()
        result["spans"] = spans
        self.audit(case_id, "system", "case.run", f"{why}: {outcome} under {TENANTS[self.tenant]['name']} in {result['total_ms']} ms")
        return result

    def latest(self, case_id: str) -> dict | None:
        r = self.q("SELECT id,result FROM runs WHERE case_id=? ORDER BY id DESC LIMIT 1", (case_id,))
        if not r:
            return None
        d = json.loads(r[0]["result"])
        d["run_id"] = r[0]["id"]
        d["human"] = self.analyst_map(case_id, "decision").get("final")
        if d.get("spread"):
            d["spread"]["ratios"] = {int(k): v for k, v in d["spread"]["ratios"].items()}
        d["spans"] = [{"step": s["step"], "kind": s["kind"], "ms": s["ms"], "status": s["status"], "attrs": json.loads(s["attrs"])} for s in self.q("SELECT * FROM spans WHERE run_id=?", (r[0]["id"],))]
        return d

    def spread_sql(self, case_id: str, run_id: int) -> dict:
        sql = "SELECT account, year, SUM(amount) AS amount FROM lines WHERE case_id=? AND run_id=? AND account IS NOT NULL GROUP BY account, year ORDER BY account, year"
        t0 = time.perf_counter()
        rows = self.q(sql, (case_id, run_id))
        ms = round((time.perf_counter() - t0) * 1000, 2)
        table: dict[str, dict[int, int]] = {}
        for r in rows:
            table.setdefault(r["account"], {})[r["year"]] = r["amount"]
        return {"sql": sql.replace("?", "…"), "ms": ms, "rows": len(rows), "table": table}

    # ---------- events ----------
    def deliver(self, case_id: str, event: str, data: dict, tamper: bool = False) -> dict:
        """Sign and send an event to the built-in receiver, retrying with backoff on 5xx. Time passing is recorded, not slept."""
        body = json.dumps({"event": event, "case_id": case_id, "data": data}, sort_keys=True, separators=(",", ":"))
        delivery = f"dlv_{len(self.q('SELECT DISTINCT delivery FROM deliveries')) + 1:04d}"
        ts = str(int(time.time()))
        sig = "t=" + ts + ",v1=" + hmac.new(WEBHOOK_SECRET.encode(), f"{ts}.{body}".encode(), hashlib.sha256).hexdigest()
        sent = body + " " if tamper else body
        backoff = [1, 5, 25]
        final = "dead-letter"
        for attempt in range(1, 5):
            code, note, sig_ok = self.receiver(sent, sig, attempt)
            self.x("INSERT INTO deliveries(delivery,case_id,event,attempt,code,sig_ok,backoff_s,at,note,body) VALUES(?,?,?,?,?,?,?,?,?,?)",
                   (delivery, case_id, event, attempt, code, int(sig_ok), backoff[attempt - 1] if code >= 500 and attempt <= 3 else 0, now(), note, body))
            if code < 500:
                final = "delivered" if code == 200 else "rejected"
                break
        return {"delivery": delivery, "status": final, "signature": sig, "attempts": len(self.q("SELECT 1 FROM deliveries WHERE delivery=?", (delivery,)))}

    def receiver(self, body: str, sig_header: str, attempt: int) -> tuple[int, str, bool]:
        if self.sink_mode == "down" or (self.sink_mode == "flaky" and attempt <= 2):
            return 503, "receiver unavailable", False
        parts = dict(p.split("=", 1) for p in sig_header.split(","))
        want = hmac.new(WEBHOOK_SECRET.encode(), f"{parts['t']}.{body}".encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(want, parts["v1"]):
            return 400, "signature does not match the body", False
        return 200, "signature verified, event accepted", True

    # ---------- model-assisted mapping ----------
    def suggest_mappings(self, case_id: str, use_model: bool) -> dict:
        res = self.latest(case_id)
        mapped = (res or {}).get("spread", {}).get("mapped", [])
        todo = [m for m in mapped if m["status"] == "review"]
        out = []
        model_note = "rules only: no model was asked"
        answers: dict[str, str] = {}
        if use_model and todo:
            prompt = "Map each line to one account id. Reply with JSON only, like {\"<line>\": \"<account id>\"}.\n" + "\n".join(
                f"{m['no']}: '{m['label']}' in section {m['section']}; allowed: {', '.join(SECTION_ACCOUNTS.get(m['section'], []))}" for m in todo)
            t0 = time.perf_counter()
            try:
                text, meta = llm.chat("You map financial statement lines to a fixed chart of accounts. Answer with JSON only.", prompt, self.sid, 200)
                s, e = text.find("{"), text.rfind("}")
                answers = {str(k): str(v) for k, v in json.loads(text[s:e + 1]).items()} if s >= 0 else {}
                model_note = f"model answered in {meta['ms']} ms via {meta['label'] or meta['tier'] or 'gateway'}"
                self.x("INSERT INTO model_calls(at,purpose,ms,ok,accepted,tokens_in,tokens_out,note) VALUES(?,?,?,?,?,?,?,?)", (now(), "map-lines", meta["ms"], 1, 0, meta["tokens_in"], meta["tokens_out"], model_note))
            except (llm.ModelUnavailable, ValueError) as e:
                model_note = f"model not used: {e}; rules suggested instead"
                self.x("INSERT INTO model_calls(at,purpose,ms,ok,accepted,tokens_in,tokens_out,note) VALUES(?,?,?,?,?,?,?,?)", (now(), "map-lines", round((time.perf_counter() - t0) * 1000), 0, 0, 0, 0, model_note))
        accepted = 0
        for m in todo:
            allowed = SECTION_ACCOUNTS.get(m["section"], [])
            sug = None
            m_ans = answers.get(str(m["no"]))
            if m_ans in allowed:
                sug = {"account": m_ans, "source": "model", "because": "the model chose it; it is in this section's allowed list"}
                accepted += 1
            elif m_ans:
                sug = None
                model_note += f" (rejected '{m_ans}' for line {m['no']}: not allowed in this section)"
            if not sug and m["hint"]:
                sug = {"account": m["hint"]["account"], "source": "rules", "because": m["hint"]["because"]}
            out.append({"line": m["no"], "label": m["label"], "current": m["account"], "suggestion": sug})
        if use_model:
            self.x("UPDATE model_calls SET accepted=? WHERE id=(SELECT MAX(id) FROM model_calls)", (accepted,))
        return {"model_note": model_note, "items": out}
