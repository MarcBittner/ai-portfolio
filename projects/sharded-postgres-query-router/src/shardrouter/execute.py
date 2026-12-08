"""Runs a plan against a cluster and proves it against the unsharded oracle."""

from __future__ import annotations

import sqlite3

from shardrouter.data import Cluster
from shardrouter.guard import Rejected, check_scatter_merge
from shardrouter.planner import Plan


def merge_partials(cluster: Cluster, scatter_sql: str, merge_sql: str,
                   shards: list[int]) -> tuple[list[str], list[tuple], int]:
    cols: list[str] = []
    pulled: list[tuple] = []
    for i in shards:
        cols, rs = cluster.run(cluster.shards[i], scatter_sql)
        pulled += rs
    con = sqlite3.connect(":memory:")
    quoted = ",".join(f'"{c}"' for c in cols)
    con.execute(f"CREATE TABLE partials ({quoted})")
    if pulled:
        con.executemany(f"INSERT INTO partials VALUES ({','.join('?' * len(cols))})", pulled)
    cur = con.execute(merge_sql)
    out_cols = [d[0] for d in cur.description]
    return out_cols, cur.fetchall(), len(pulled)


def execute(cluster: Cluster, plan: Plan) -> dict:
    if plan.kind == "direct":
        cols, rs = cluster.run(cluster.shards[plan.shards[0]], plan.scatter_sql)
        return {"cols": cols, "rows": rs, "pulled": len(rs)}
    cols, rs, pulled = merge_partials(cluster, plan.scatter_sql, plan.merge_sql, plan.shards)
    return {"cols": cols, "rows": rs, "pulled": pulled}


def _norm(v):
    return round(v, 6) if isinstance(v, float) else v


def same(a: list[tuple], b: list[tuple], ordered: bool) -> bool:
    na = [tuple(_norm(v) for v in r) for r in a]
    nb = [tuple(_norm(v) for v in r) for r in b]
    if ordered:
        return na == nb
    return sorted(map(repr, na)) == sorted(map(repr, nb))


def oracle(cluster: Cluster, sql: str) -> tuple[list[str], list[tuple]]:
    return cluster.run(cluster.oracle, sql)


def prove(cluster: Cluster, sql: str, got: dict) -> dict:
    cols, want = oracle(cluster, sql)
    ordered = " order by " in sql.lower()
    return {"equal": same(got["rows"], want, ordered), "oracle_rows": len(want),
            "oracle_preview": [list(r) for r in want[:6]]}


def check_proposal(cluster: Cluster, sql: str, scatter: str, merge: str) -> dict:
    """Guard, execute on every shard, merge, compare with the oracle. Raises Rejected."""
    check_scatter_merge(scatter, merge)
    try:
        cols, rs, pulled = merge_partials(cluster, scatter, merge, list(range(cluster.n)))
    except sqlite3.Error as exc:
        raise Rejected(f"the proposal does not run: {exc}") from exc
    got = {"cols": cols, "rows": rs, "pulled": pulled}
    proof = prove(cluster, sql, got)
    if not proof["equal"]:
        raise Rejected("result differs from the unsharded database "
                       f"({len(rs)} rows vs {proof['oracle_rows']})")
    return {**got, **proof}
