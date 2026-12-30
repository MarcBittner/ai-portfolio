"""A visitor's SQL runs on the server: every way out of a plain read must be refused."""

import sys
import time

from viewgate import data, engine

ATTACKS = [
    "DELETE FROM raw_spend",
    "DROP TABLE raw_spend",
    "SELECT 1; DELETE FROM raw_spend",
    "ATTACH DATABASE '/tmp/x.db' AS x",
    "PRAGMA database_list",
    "SELECT * FROM pragma_database_list",
    "SELECT * FROM sqlite_master",
    "SELECT load_extension('/tmp/x.so')",
    "WITH x AS (SELECT 1) DELETE FROM raw_spend",
    "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM n) SELECT count(*) FROM n",
    "SELECT length(zeroblob(1000000000))",
    "SELECT randomblob(100000000)",
    "SELECT printf('%.*c', 1000000000, 'x')",
    "SELECT replace(hex(1111111111), '1', hex(zeroblob(9000)))",
    "SELECT count(*) FROM raw_spend a, raw_spend b, raw_spend c, raw_spend d",
    "SELECT a.* FROM raw_spend a, raw_spend b",
    "/**/" * 900 + "x",
]


def test_every_attack_is_refused():
    for sql in ATTACKS:
        start = time.time()
        try:
            engine.execute(sql)
        except engine.Refused:
            pass
        else:
            raise AssertionError(f"ran: {sql[:80]}")
        assert time.time() - start < 5, sql[:80]
    assert engine.execute(data.LIVE_SQL)[1]


if __name__ == "__main__":
    test_every_attack_is_refused()
    sys.exit(0)
