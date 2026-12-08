"""Traffic in SQLite; the per-account feature layer is plain SQL (window functions for gaps and enumeration)."""

import math
import sqlite3

from botdetect.gen import DAY, generate

SQL_ACCOUNT = """
SELECT a.id, a.signup_t, a.email_domain, a.fp, a.auth, a.registered, a.truth,
       COUNT(e.t) AS n_req,
       SUM(e.action = 'download') AS n_dl,
       SUM(e.action = 'like') AS n_like,
       SUM(e.action IN ('list', 'api')) AS n_list,
       COUNT(DISTINCT e.repo) AS n_repos,
       COUNT(DISTINCT e.ip24) AS n_ip,
       COUNT(DISTINCT e.ua) AS n_ua,
       COUNT(DISTINCT CAST(e.t / 3600 AS INT)) AS n_hours,
       AVG(e.kind IN ('dc', 'cloud')) AS share_dc,
       AVG(e.kind = 'verified') AS share_verified,
       AVG(e.ua LIKE 'researchbot/%') AS share_crawler_ua
FROM accounts a JOIN events e ON e.acct = a.id
GROUP BY a.id
"""

SQL_GAPS = """
WITH g AS (SELECT acct, t - LAG(t) OVER (PARTITION BY acct ORDER BY t) AS gap FROM events)
SELECT acct, COUNT(gap) AS n, AVG(gap) AS m, AVG(gap * gap) AS m2 FROM g WHERE gap IS NOT NULL GROUP BY acct
"""

SQL_SEQ = """
WITH s AS (SELECT acct, repo - LAG(repo) OVER (PARTITION BY acct ORDER BY t) AS d FROM events WHERE action IN ('list', 'api'))
SELECT acct, AVG(d = 1 OR d = -299) AS seq FROM s WHERE d IS NOT NULL GROUP BY acct
"""

FEATS = ["l_req", "l_dl", "l_like", "l_list", "n_ip", "n_ua", "n_hours", "share_dc", "gap_cv", "seq", "interact", "l_age"]


class Traffic:
    def __init__(self, campaign: int):
        self.campaign = campaign
        d = generate(campaign)
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.execute("CREATE TABLE accounts (id TEXT PRIMARY KEY, signup_t REAL, email_domain TEXT, fp TEXT, auth TEXT, registered INT, truth TEXT)")
        self.db.execute("CREATE TABLE events (acct TEXT, t REAL, ip24 TEXT, kind TEXT, ua TEXT, action TEXT, repo INT)")
        self.db.executemany("INSERT INTO accounts VALUES (:id,:signup_t,:email_domain,:fp,:auth,:registered,:truth)", d["accounts"])
        self.db.executemany("INSERT INTO events VALUES (?,?,?,?,?,?,?)", d["events"])
        self.db.execute("CREATE INDEX ev_acct ON events (acct, t)")
        self.n_events = len(d["events"])
        self.rows = self._features()

    def _features(self) -> dict[str, dict]:
        cur = self.db.execute(SQL_ACCOUNT)
        cols = [c[0] for c in cur.description]
        rows = {r[0]: dict(zip(cols, r, strict=True)) for r in cur}
        gaps = {r[0]: r[1:] for r in self.db.execute(SQL_GAPS)}
        seq = dict(self.db.execute(SQL_SEQ).fetchall())
        for aid, r in rows.items():
            n, m, m2 = gaps.get(aid, (0, 0.0, 0.0))
            r["gap_cv"] = math.sqrt(max(0.0, m2 - m * m)) / m if n >= 3 and m > 0 else 1.5
            r["seq"] = seq.get(aid, 0.0) or 0.0
            r["interact"] = (r["n_dl"] + r["n_like"]) / r["n_req"]
            r["l_age"] = math.log1p(max(0.0, -r["signup_t"]) / DAY)
            for k in ("req", "dl", "like", "list"):
                r["l_" + k] = math.log1p(r["n_" + k])
        return rows

    def interacted(self) -> dict[str, set[int]]:
        out: dict[str, set[int]] = {}
        for a, repo in self.db.execute("SELECT DISTINCT acct, repo FROM events WHERE action IN ('download', 'like')"):
            out.setdefault(a, set()).add(repo)
        return out

    def repeated(self, n: int) -> list[tuple[str, int]]:
        return self.db.execute("SELECT acct, repo FROM events WHERE action = 'download' GROUP BY acct, repo HAVING COUNT(*) >= ?", (n,)).fetchall()

    def member_evidence(self, ids: list[str]) -> dict:
        q = ",".join("?" * len(ids))
        ips = self.db.execute(f"SELECT COUNT(DISTINCT ip24) FROM events WHERE acct IN ({q})", ids).fetchone()[0]
        uas = [r[0] for r in self.db.execute(f"SELECT ua FROM events WHERE acct IN ({q}) GROUP BY ua ORDER BY COUNT(DISTINCT acct) DESC LIMIT 3", ids)]
        top = self.db.execute(f"SELECT repo, COUNT(DISTINCT acct) c FROM events WHERE acct IN ({q}) AND action IN ('download','like') GROUP BY repo ORDER BY c DESC, repo LIMIT 5", ids).fetchall()
        return {"subnets": ips, "top_user_agents": uas, "top_target_repos": [{"repo": r, "accounts": c} for r, c in top]}


