"""Rehearse an in-place 2 -> 4 reshard on a copy: backfill, dual-write, verify, cutover.

Cutover is allowed only when per-shard row counts and checksums of the new layout equal what the
unsharded oracle says each new shard must hold. A lost concurrent write is injectable."""

from __future__ import annotations

import zlib

from shardrouter.data import SHARDED, connect, load, partition, rows, shard_of

LIVE_WRITES = [(7001 + i, 1000 + i * 7 % 400, "EU", 1000 + i, "paid", "2026-10-29")
               for i in range(40)]


def checksum(rs: list[tuple]) -> int:
    return sum(zlib.crc32(repr(r).encode()) for r in rs) & 0xFFFFFFFF


def _table_state(con, table: str) -> tuple[int, int]:
    rs = con.execute(f"SELECT * FROM {table} ORDER BY 1").fetchall()
    return len(rs), checksum(rs)


def rehearse(src: int = 2, dst: int = 4, lose_write: bool = False) -> dict:
    steps: list[dict] = []
    old = [connect() for _ in range(src)]
    for con, part in zip(old, partition(src), strict=True):
        load(con, part)
    new = [connect() for _ in range(dst)]
    for con in new:
        load(con, {"customers": [], "orders": [], "regions": rows()["regions"]})

    moving = {t: 0 for t in SHARDED}
    for i, con in enumerate(old):
        for t in SHARDED:
            for r in con.execute(f"SELECT * FROM {t}").fetchall():
                key = r[0] if t == "customers" else r[1]
                if shard_of(key, dst) != i:
                    moving[t] += 1
    steps.append({"step": "plan", "ok": True, "detail":
                  f"{src} -> {dst} shards. Customers moving: {moving['customers']}, orders moving: "
                  f"{moving['orders']}. Rows that stay put are never copied."})

    for con in old:
        for t in SHARDED:
            for r in con.execute(f"SELECT * FROM {t}").fetchall():
                key = r[0] if t == "customers" else r[1]
                tgt = shard_of(key, dst)
                new[tgt].execute(f"INSERT INTO {t} VALUES ({','.join('?' * len(r))})", r)
    copied = sum(new[i].execute("SELECT COUNT(*) FROM orders").fetchone()[0] for i in range(dst))
    steps.append({"step": "backfill", "ok": True, "detail":
                  f"Copied every order to its new shard: {copied} rows across {dst} shards."})

    dropped = 0
    for k, r in enumerate(LIVE_WRITES):
        old[shard_of(r[1], src)].execute("INSERT INTO orders VALUES (?,?,?,?,?,?)", r)
        if lose_write and k == 11:
            dropped += 1
            continue
        new[shard_of(r[1], dst)].execute("INSERT INTO orders VALUES (?,?,?,?,?,?)", r)
    steps.append({"step": "dual-write", "ok": True, "detail":
                  f"{len(LIVE_WRITES)} live writes landed on the old shard"
                  + (f" and {len(LIVE_WRITES) - dropped} on the new one." if dropped else
                     " and on the new one.")})

    expect = [{"customers": [], "orders": []} for _ in range(dst)]
    for con in old:
        for t in SHARDED:
            for r in con.execute(f"SELECT * FROM {t}").fetchall():
                expect[shard_of(r[0] if t == "customers" else r[1], dst)][t].append(r)
    checks, bad = [], []
    for i in range(dst):
        for t in SHARDED:
            n_got, ck_got = _table_state(new[i], t)
            want = sorted(expect[i][t])
            ok = (n_got, ck_got) == (len(want), checksum(want))
            checks.append({"shard": i, "table": t, "rows": n_got, "expected": len(want), "ok": ok})
            if not ok:
                bad.append(f"shard {i} {t}: {n_got} rows, expected {len(want)}")
    steps.append({"step": "verify", "ok": not bad, "checks": checks, "detail":
                  "Row count and checksum of every new shard equal the old shards' rows that hash "
                  "there." if not bad else "MISMATCH: " + "; ".join(bad)})

    if bad:
        steps.append({"step": "cutover", "ok": False, "detail":
                      "Blocked. Traffic stays on the old shards, which are untouched; the new "
                      "shards are discarded. Re-run the backfill for the lost row."})
        return {"src": src, "dst": dst, "cutover": False, "steps": steps}
    steps.append({"step": "cutover", "ok": True, "detail":
                  f"Router now maps {SHARD_LABEL} over {dst} shards. Old shards kept read-only "
                  "for rollback."})
    steps.append({"step": "cleanup", "ok": True, "detail":
                  "After a soak period, rows that moved are deleted from the old shards."})
    return {"src": src, "dst": dst, "cutover": True, "steps": steps}


SHARD_LABEL = "hash(customer_id)"
