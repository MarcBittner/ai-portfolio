import datetime as dt
import random
import threading

from django.db import connection

from .models import Merchant, Transaction

IDX = "tx_merchant_ts"
N_MERCHANTS = 40
N_TX = 120_000
START = dt.datetime(2026, 9, 1)
BRANDS = ["visa", "mastercard", "amex", "discover"]
_ready = False
LOCK = threading.Lock()


def bootstrap():
    global _ready
    if _ready:
        return
    with connection.cursor() as c:
        c.execute("select name from sqlite_master where type='table' and name='desk_transaction'")
        exists = c.fetchone() is not None
    if not exists:
        with connection.schema_editor() as se:
            se.create_model(Merchant)
            se.create_model(Transaction)
        rnd = random.Random(7)
        Merchant.objects.bulk_create([Merchant(name=f"Merchant {i:02d}") for i in range(1, N_MERCHANTS + 1)])
        span = 90 * 86400
        rows = []
        for _ in range(N_TX):
            m = min(int(rnd.paretovariate(1.2)), N_MERCHANTS)
            rows.append(Transaction(merchant_id=m, ts=START + dt.timedelta(seconds=rnd.randrange(span)), amount_cents=rnd.randrange(200, 40000), card_brand=rnd.choice(BRANDS), status="declined" if rnd.random() < 0.06 else "settled"))
        Transaction.objects.bulk_create(rows, batch_size=5000)
        set_index(True)
    _ready = True


def has_index():
    with connection.cursor() as c:
        c.execute("select 1 from sqlite_master where type='index' and name=%s", [IDX])
        return c.fetchone() is not None


def set_index(on):
    with connection.cursor() as c:
        if on and not has_index():
            c.execute(f"create index {IDX} on desk_transaction (merchant_id, ts)")
        elif not on and has_index():
            c.execute(f"drop index {IDX}")
        c.execute("analyze")


def plan(sql, params=()):
    with connection.cursor() as c:
        c.execute("explain query plan " + sql, params)
        return [r[3] for r in c.fetchall()]
