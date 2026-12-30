"""A visitor's SQL runs on the server: every way out of a plain read must be refused."""

import sys
import time

from modeldesk import engine

ATTACKS = [
    "DELETE FROM raw_ad_spend",
    "/**/" * 900 + "x",
    "SELECT 1; DELETE FROM raw_ad_spend",
    "ATTACH DATABASE '/tmp/x.db' AS x",
    "PRAGMA database_list",
    "SELECT * FROM pragma_database_list",
    "SELECT load_extension('/tmp/x.so')",
    "WITH x AS (SELECT 1) DELETE FROM raw_ad_spend",
    "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM n) SELECT count(*) FROM n",
    "SELECT length(zeroblob(1000000000))",
    "SELECT randomblob(100000000)",
    "SELECT printf('%.*c', 1000000000, 'x')",
    "SELECT replace(replace(replace('aaaaaaaaaa','a','aaaaaaaaaa'),'a','aaaaaaaaaa'),'a','aaaaaaaaaa')",
    "SELECT count(*) FROM raw_ad_spend a, raw_ad_spend b, raw_ad_spend c",
    "SELECT a.row_id FROM raw_ad_spend a, raw_ad_spend b ORDER BY a.cost_cents + b.cost_cents",
    "SELECT group_concat(market) FROM raw_ad_spend",
]

bad = 0
for sql in ATTACKS:
    started = time.time()
    try:
        engine.execute(sql)
        print("RAN", sql)
        bad += 1
    except engine.Refused as error:
        took = time.time() - started
        bad += took > 10
        print(f"refused {took:.1f}s {sql[:60]!r}: {error}")
assert engine.execute("SELECT count(*) FROM raw_ad_spend")[1] == [[1008]], "data changed"
sys.exit(1 if bad else 0)
