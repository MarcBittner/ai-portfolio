"""Registry, offline reference model, eval gate and metering. Code decides; the model only labels."""
from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
import threading
from pathlib import Path

from .data import CASES, SAMPLES, TENANTS, THEMES
from .workflow import COMPLETION_FLOOR, run_pipeline

PROMPTS = Path(__file__).parent / "prompts" / "comment-theme"
FEATURE = "comment-theme"
PRICE_IN, PRICE_OUT = 3.0, 15.0  # USD per 1M tokens: a reference list price, billed whichever tier answered
ACCURACY_FLOOR = 0.80
MAX_CLASS_DROP = 0.15
MAX_TOKEN_GROWTH = 2.5


def tokens(text: str) -> int:
    return max(1, math.ceil(len(text) / 4))


def cost(prompt_tokens: int, completion_tokens: int) -> float:
    return (prompt_tokens * PRICE_IN + completion_tokens * PRICE_OUT) / 1e6


def parse_themes(prompt: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for line in prompt.splitlines():
        m = re.match(r"^- ([a-z]+):(.*)$", line)
        if m:
            out[m[1]] = [k.strip().lower() for k in m[2].split(",") if k.strip()]
    return out


def _hit(word: str, kw: str) -> bool:
    return word == kw or (len(kw) >= 5 and word.startswith(kw[:5]))


def reference_model(prompt: str, comment: str) -> str:
    """Keyword classifier that reads its theme definitions from the prompt text, so editing the prompt changes behaviour."""
    themes = parse_themes(prompt)
    words = re.findall(r"[a-z][a-z-]*", comment.lower())
    best, best_score = "other", 0
    for name, kws in themes.items():
        score = sum(1 for kw in kws if any(_hit(w, kw) for w in words))
        if score > best_score:
            best, best_score = name, score
    return best if best in themes else "other"


def parse_label(raw: str, prompt: str) -> str | None:
    themes = set(parse_themes(prompt)) or set(THEMES)
    for w in re.findall(r"[a-z]+", raw.lower()):
        if w in themes:
            return w
    return None


def evaluate_prompt(prompt: str) -> dict:
    per = {t: [0, 0] for t in THEMES}
    wrong = []
    for comment, gold in CASES:
        pred = reference_model(prompt, comment)
        per[gold][1] += 1
        if pred == gold:
            per[gold][0] += 1
        else:
            wrong.append({"comment": comment, "gold": gold, "predicted": pred})
    ok = sum(v[0] for v in per.values())
    return {"workflow_completion": workflow_completion(prompt), "accuracy": round(ok / len(CASES), 4), "n": len(CASES), "prompt_tokens": tokens(prompt),
            "recall": {t: round(v[0] / v[1], 4) for t, v in per.items()}, "wrong": wrong}


def workflow_completion(prompt: str) -> float:
    rows = [r for r in run_pipeline()["clean"] if r["gold"]]
    return round(sum(reference_model(prompt, r["text"]) == r["gold"] for r in rows) / len(rows), 4)


def gate(candidate: dict, baseline: dict | None) -> list[dict]:
    checks = [{"name": "accuracy floor", "pass": candidate["accuracy"] >= ACCURACY_FLOOR,
               "detail": f"accuracy {candidate['accuracy']:.2f}, floor {ACCURACY_FLOOR:.2f}"}]
    comp = candidate["workflow_completion"]
    checks.append({"name": "agent workflow completion", "pass": comp >= COMPLETION_FLOOR,
                   "detail": f"{comp:.2f} of pipeline rows routed to the right owner, floor {COMPLETION_FLOOR:.2f}"})
    if baseline is not None:
        drops = {t: round(baseline["recall"][t] - candidate["recall"][t], 4) for t in THEMES}
        worst = max(drops, key=lambda t: drops[t])
        checks.append({"name": "no theme regresses", "pass": drops[worst] <= MAX_CLASS_DROP,
                       "detail": f"largest recall drop vs production: {worst} {max(drops[worst], 0):.2f} (limit {MAX_CLASS_DROP:.2f})"})
        growth = candidate["prompt_tokens"] / baseline["prompt_tokens"]
        checks.append({"name": "prompt cost", "pass": growth <= MAX_TOKEN_GROWTH,
                       "detail": f"{candidate['prompt_tokens']} prompt tokens, {growth:.2f}x production (limit {MAX_TOKEN_GROWTH:.1f}x)"})
    return checks


def load_seed() -> tuple[list[dict], dict]:
    versions = []
    for v in ("v1", "v2", "v3"):
        d = json.loads((PROMPTS / f"{v}.json").read_text())
        versions.append({"version": d["version"], "note": d["note"], "text": d["text"]})
    return versions, json.loads((PROMPTS / "manifest.json").read_text())


class Platform:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        versions, manifest = load_seed()
        self.versions: dict[str, dict] = {}
        for v in versions:
            self._add(v["version"], v["text"], v["note"])
        self.production = manifest["production"]
        self.versions[self.production]["status"] = "production"
        self.pins: dict[str, str] = dict(manifest["pins"])
        self.reports: dict[str, dict] = {}
        self.history: list[dict] = [{"event": "initial production", "version": self.production, "by": "seed"}]
        self.day = 1
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.execute("create table events(day int, tenant text, feature text, version text, tier text, status text,"
                        " prompt_tokens int, completion_tokens int, cost_usd real)")

    def _add(self, version: str, text: str, note: str) -> dict:
        v = {"version": version, "text": text, "note": note, "status": "candidate",
             "hash": hashlib.sha256(text.encode()).hexdigest()[:10]}
        self.versions[version] = v
        return v

    def new_version(self, text: str, note: str) -> dict:
        with self.lock:
            n = max(int(k[1:]) for k in self.versions) + 1
            return self._add(f"v{n}", text, note)

    def effective_version(self, tenant: str) -> str:
        return self.pins.get(tenant, self.production)

    def evaluate(self, version: str) -> dict:
        with self.lock:
            v = self.versions[version]
            cand = evaluate_prompt(v["text"])
            base = evaluate_prompt(self.versions[self.production]["text"]) if version != self.production else None
            checks = gate(cand, base)
            rep = {"version": version, "hash": v["hash"], "baseline": self.production if base else None,
                   "baseline_accuracy": base["accuracy"] if base else None, **cand, "checks": checks,
                   "passed": all(c["pass"] for c in checks)}
            self.reports[version] = rep
            return rep

    def promote(self, version: str) -> dict:
        with self.lock:
            rep = self.reports.get(version)
            v = self.versions[version]
            if version == self.production:
                raise ValueError("already production")
            if rep is None or rep["hash"] != v["hash"] or rep["baseline"] != self.production:
                raise ValueError("no gate report for this exact prompt text against the current production version; run the gate first")
            if not rep["passed"]:
                bad = "; ".join(c["detail"] for c in rep["checks"] if not c["pass"])
                raise PermissionError("gate failed: " + bad)
            prev = self.production
            self.versions[prev]["status"] = "retired"
            v["status"] = "production"
            self.production = version
            self.history.append({"event": "promoted", "version": version, "replaces": prev, "by": "release-manager"})
            return {"production": version}

    def rollback(self) -> dict:
        with self.lock:
            moves = [h for h in self.history if h["event"] == "promoted"]
            if not moves or moves[-1]["version"] != self.production:
                raise ValueError("nothing to roll back: production was not set by a promotion")
            last = moves[-1]
            self.versions[self.production]["status"] = "retired"
            self.versions[last["replaces"]]["status"] = "production"
            self.production = last["replaces"]
            self.history.append({"event": "rolled back", "version": last["version"], "restores": self.production, "by": "release-manager"})
            last["event"] = "promoted (rolled back)"
            return {"production": self.production}

    def canary(self, version: str, tenant: str) -> dict:
        with self.lock:
            rep = self.reports.get(version)
            if rep is None or rep["hash"] != self.versions[version]["hash"] or not rep["passed"]:
                raise PermissionError("canary needs a passing gate report for this exact prompt text")
            self.pins[tenant] = version
            self.history.append({"event": "canary", "version": version, "tenant": tenant, "by": "release-manager"})
            return {"tenant": tenant, "effective": version}

    def label_for_version(self, version: str, text: str) -> str:
        return reference_model(self.versions[version]["text"], text)

    def spend(self, tenant: str) -> float:
        r = self.db.execute("select coalesce(sum(cost_usd),0) from events where tenant=?", (tenant,)).fetchone()
        return round(r[0], 6)

    def record(self, tenant: str, version: str, tier: str, status: str, pt: int, ct: int) -> float:
        c = cost(pt, ct) if status == "ok" else 0.0
        self.db.execute("insert into events values (?,?,?,?,?,?,?,?,?)", (self.day, tenant, FEATURE, version, tier, status, pt, ct, c))
        return c

    def budget_state(self, tenant: str) -> str:
        spent, budget = self.spend(tenant), TENANTS[tenant]["budget"]
        return "exhausted" if spent >= budget else "warning" if spent >= 0.8 * budget else "ok"

    def classify(self, tenant: str, comment: str, label_fn=None) -> dict:
        with self.lock:
            version = self.effective_version(tenant)
            prompt = self.versions[version]["text"]
            state = self.budget_state(tenant)
            if state == "exhausted":
                self.record(tenant, version, "none", "throttled", 0, 0)
                raise PermissionError(f"{tenant} has used its monthly budget of ${TENANTS[tenant]['budget']:.2f}; call refused")
            tier, note = "offline", "offline reference model (keyword classifier driven by the prompt's theme definitions)"
            label = reference_model(prompt, comment)
            pt, ct = tokens(prompt) + tokens(comment), 2
        if label_fn is not None:
            res = label_fn(prompt, comment)
            got = parse_label(res["text"], prompt) if res.get("text") else None
            if got:
                label, tier, note = got, res["tier"], res["label"]
                pt, ct = res.get("prompt_tokens") or pt, res.get("completion_tokens") or tokens(res["text"])
            else:
                note = f"live model unavailable or off-list ({res.get('label', 'no answer')}); offline reference model answered"
        with self.lock:
            c = self.record(tenant, version, tier, "ok", pt, ct)
            return {"tenant": tenant, "version": version, "label": label, "tier": tier, "tier_note": note,
                    "prompt_tokens": pt, "completion_tokens": ct, "cost_usd": round(c, 6),
                    "budget_state": self.budget_state(tenant)}

    def simulate(self, days: int) -> dict:
        throttled = 0
        with self.lock:
            for _ in range(days):
                for tenant, t in TENANTS.items():
                    for i in range(t["volume"]):
                        seed = hashlib.sha256(f"{self.day}{tenant}{i}".encode()).digest()[0]
                        comment = CASES[seed % len(CASES)][0] if seed % 7 else SAMPLES[seed % len(SAMPLES)]
                        try:
                            self.classify(tenant, comment)
                        except PermissionError:
                            throttled += 1
                self.day += 1
        return {"day": self.day, "throttled": throttled}

    def usage(self, tenant: str | None = None) -> dict:
        where, args = ("where tenant=?", (tenant,)) if tenant else ("", ())
        q = self.db.execute
        by_tenant = [dict(zip(("tenant", "calls", "throttled", "prompt_tokens", "completion_tokens", "cost_usd"), r, strict=True)) for r in q(
            f"select tenant, sum(status='ok'), sum(status='throttled'), coalesce(sum(prompt_tokens),0),"
            f" coalesce(sum(completion_tokens),0), coalesce(sum(cost_usd),0) from events {where} group by tenant order by tenant", args)]
        by_version = [dict(zip(("tenant", "version", "calls", "cost_usd"), r, strict=True)) for r in q(
            f"select tenant, version, count(*), coalesce(sum(cost_usd),0) from events {where} and status='ok' group by tenant, version"
            if where else "select tenant, version, count(*), coalesce(sum(cost_usd),0) from events where status='ok' group by tenant, version", args)]
        by_day = [dict(zip(("day", "cost_usd"), r, strict=True)) for r in q(
            f"select day, coalesce(sum(cost_usd),0) from events {where} group by day order by day", args)]
        for row in by_tenant:
            b = TENANTS[row["tenant"]]["budget"]
            row.update(cost_usd=round(row["cost_usd"], 6), budget=b, used_pct=round(100 * row["cost_usd"] / b, 1))
        for row in by_version:
            row["cost_usd"] = round(row["cost_usd"], 6)
        for row in by_day:
            row["cost_usd"] = round(row["cost_usd"], 6)
        return {"by_tenant": by_tenant, "by_version": by_version, "by_day": by_day, "day": self.day}
