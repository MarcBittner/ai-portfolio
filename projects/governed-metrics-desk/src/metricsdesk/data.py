"""Invented orders, returns and factory shipments, the same on every run."""
import datetime as dt

TODAY = dt.date(2026, 12, 21)
DAYS = 112
FEEDS = {
    "normal": "Today's load, all feeds arrived",
    "late_factory": "Factory shipment feed is two days late",
    "missing_orders": "Half of yesterday's orders never arrived",
    "double_load": "Yesterday's orders were loaded twice",
}


def load(con, feed):
    if feed not in FEEDS:
        raise ValueError(f"unknown feed: {feed}")
    yesterday = TODAY - dt.timedelta(days=1)
    checked = f"timestamp '{TODAY} 07:00:00'"
    con.execute("create schema if not exists raw")
    con.execute(f"create or replace table raw.clock as select {checked} as checked_at")
    # md5 rather than hash(): the same rows on any DuckDB version.
    con.execute("create or replace macro pick(n, salt, m) as "
                "(('0x' || substr(md5(n::varchar || salt), 1, 8))::bigint % m)")
    con.execute(f"""
        create or replace table raw.orders as
        with base as (
            select d, (d * 1000 + i) as n, date '{yesterday}' - d::int as order_date
            from range({DAYS}) t(d), range(240) u(i)
            where i < 200 + pick(d, 'size', 16)
                + case when dayofweek(date '{yesterday}' - d::int) in (0, 6) then 25 else 0 end
        )
        select 'R' || n as order_id, order_date,
            ['United States','United States','United States','United States','Canada','United Kingdom','Germany',
             'Australia'][pick(n, 'region', 8) + 1] as region,
            ['Online store','Online store','Online store','Online store','Wholesale','Marketplace']
                [pick(n, 'channel', 6) + 1] as channel,
            'Factory ' || (pick(n, 'plant', 7) + 1) as plant,
            ['Washable rugs','Washable rugs','Washable rugs','Rug pads','Doormats']
                [pick(n, 'line', 5) + 1] as product_line,
            (60 + pick(n, 'gross', 280))::double as gross,
            (case when pick(n, 'disc', 4) = 0 then 20 else 0 end)::double as discount,
            pick(n, 'cancel', 40) = 0 as cancelled,
            {checked} - interval 3 hour as loaded_at
        from base
    """)
    con.execute(f"""
        create or replace table raw.returns as
        select order_id, gross - discount as refund from raw.orders
        where pick(order_id, 'return', 100) < case when product_line = 'Washable rugs' then 8 else 4 end
          and not cancelled and order_date < date '{yesterday}' - 5
    """)
    late = feed == "late_factory"
    con.execute(f"""
        create or replace table raw.shipments as
        select order_id,
            order_date + (case when pick(order_id, 'ship', 100) < case when plant = 'Factory 3' then 22 else 6 end
                          then 4 else 1 end) as shipped_date,
            {checked} - interval {"52" if late else "2"} hour as loaded_at
        from raw.orders
        where not cancelled and order_date < date '{yesterday}' - {2 if late else 0}
    """)
    if feed == "missing_orders":
        con.execute(f"delete from raw.orders where order_date = date '{yesterday}' and pick(order_id, 'lost', 2) = 0")
    if feed == "double_load":
        con.execute(f"insert into raw.orders select * from raw.orders where order_date = date '{yesterday}'")
