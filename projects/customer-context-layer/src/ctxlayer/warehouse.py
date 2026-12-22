"""The dbt-built DuckDB warehouse, copied at start so visitors' decisions never touch the build."""
import os
import shutil
import tempfile
import threading

import duckdb

PERSON_COLUMNS = ("person_id", "display_name", "crm_id", "email", "phone", "record_count", "sources", "email_consent",
                  "lifetime_value", "orders", "last_order_on", "open_cart_item")


class Warehouse:
    def __init__(self, built: str | None = None):
        self.built = built or os.environ.get("WAREHOUSE", "warehouse.duckdb")
        self.lock = threading.RLock()
        self.dir = tempfile.mkdtemp(prefix="ctx-")
        self.con = None
        self.reset()

    def reset(self) -> None:
        with self.lock:
            if self.con:
                self.con.close()
            live = os.path.join(self.dir, os.path.basename(self.built))  # views name the catalog after the file
            shutil.copyfile(self.built, live)
            self.con = duckdb.connect(live)
            self.con.execute("set memory_limit='96MB'; set threads=1; set enable_progress_bar=false")

    def rows(self, sql: str, args: list | None = None) -> list[dict]:
        with self.lock:
            cur = self.con.execute(sql, args or [])
            names = [d[0] for d in cur.description]
            return [dict(zip(names, r, strict=True)) for r in cur.fetchall()]

    def threshold(self) -> float:
        return self.rows("select auto_merge_at from gold.match_settings")[0]["auto_merge_at"]

    def set_threshold(self, value: float) -> None:
        with self.lock:
            self.con.execute("update gold.match_settings set auto_merge_at = ?", [value])

    def decide(self, record_a: str, record_b: str, decision: str) -> None:
        with self.lock:
            known = self.rows("select 1 from silver.match_candidates where record_a = ? and record_b = ?",
                              [record_a, record_b])
            if not known:
                raise KeyError("no such pair")
            self.con.execute("delete from gold.steward_decisions where record_a = ? and record_b = ?",
                             [record_a, record_b])
            self.con.execute("insert into gold.steward_decisions values (?, ?, ?)", [record_a, record_b, decision])

    def summary(self) -> dict:
        return self.rows("""select (select count(*) from silver.records) as records,
            (select count(*) from gold.customer_360) as people""")[0]

    def quality(self) -> dict:
        """Pairwise precision and recall against the answer key, which no model reads."""
        r = self.rows("""
            with t as (select b.record_id, b.person_id, e.true_person
                       from gold.identity_bridge b join bronze.eval_truth e using (record_id)),
            pairs as (select x.person_id = y.person_id as joined, x.true_person = y.true_person as same
                      from t x join t y on x.record_id < y.record_id
                      where x.person_id = y.person_id or x.true_person = y.true_person)
            select count(*) filter (where joined and same) as right_links,
                   count(*) filter (where joined) as made, count(*) filter (where same) as true_links
            from pairs""")[0]
        mixed = self.rows("""select count(*) as n from (select person_id from gold.identity_bridge
            join bronze.eval_truth using (record_id) group by 1 having count(distinct true_person) > 1)""")[0]["n"]
        return {"precision": round(r["right_links"] / max(r["made"], 1), 3),
                "recall": round(r["right_links"] / max(r["true_links"], 1), 3), "mixed_people": mixed}

    def pairs(self) -> dict:
        all_pairs = self.rows("""
            select m.*, s.decision,
                   case when s.decision = 'approve' then 'approved' when s.decision = 'reject' then 'rejected'
                        when m.score >= t.auto_merge_at and not m.conflict then 'merged' else 'waiting' end as state
            from silver.match_candidates m cross join gold.match_settings t
            left join gold.steward_decisions s using (record_a, record_b)
            order by (s.decision is not null), m.conflict desc, m.score desc, m.record_a, m.record_b""")
        counts = {k: sum(p["state"] == k for p in all_pairs) for k in ("waiting", "merged", "approved", "rejected")}
        return {"counts": counts, "pairs": all_pairs}

    def people(self, q: str = "") -> list[dict]:
        return self.rows("""select person_id, display_name, record_count, sources, lifetime_value, email_consent
            from gold.customer_360 where display_name ilike ? order by record_count desc, lifetime_value desc,
            person_id limit 12""", [f"%{q}%"])

    def person(self, person_id: str) -> dict:
        with self.lock:
            found = self.rows("select * from gold.customer_360 where person_id = ?", [person_id])
            if not found:
                raise KeyError("no such person")
            records = self.rows("""select r.record_id, r.source, r.first_name, r.last_name, r.email, r.phone
                from gold.identity_bridge b join silver.records r using (record_id)
                where b.person_id = ? order by r.source, r.record_id""", [person_id])
            links = self.rows("""select e.record_a, e.record_b, e.reason from gold.identity_edges e
                join gold.identity_bridge b on b.record_id = e.record_a where b.person_id = ?
                order by 3, 1""", [person_id])
        return {**found[0], "records": records, "links": links}
