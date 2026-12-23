import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from . import data, ledger

SCHEMA = Path(__file__).with_name("schema.sql").read_text()


def connect() -> psycopg.Connection:
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def reset() -> None:
    rows = data.transactions()
    with connect() as c:
        c.execute(SCHEMA)
        with c.cursor() as cur:
            cur.executemany("INSERT INTO fx_rate VALUES (%s,%s,%s)",
                            [(cur_, m, r) for cur_, rates in data.RATES.items() for m, r in zip(data.MONTHS, rates)])
            cur.executemany("INSERT INTO txn VALUES (%s,%s,%s,%s,%s,%s,%s)", rows)
            cur.executemany("INSERT INTO pending_change VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                            [(i, *ch) for i, ch in enumerate(data.pending_changes(rows))])
        ledger.rebuild(c)
        c.execute("INSERT INTO signed_off SELECT month, sum(usd) FROM rollup WHERE month = ANY(%s) GROUP BY month",
                  (data.CLOSED,))
