import os
from datetime import timedelta

from sqlalchemy import Engine, create_engine, insert
from sqlalchemy.orm import Session

from . import sim
from .tables import Base, DayAhead, Node, RealTime

_engines: dict[str, Engine] = {}


def engine() -> Engine:
    url = os.environ["DATABASE_URL"]
    if url not in _engines:
        driver_url = url.replace("postgres://", "postgresql://", 1).replace("postgresql://", "postgresql+psycopg://", 1)
        _engines[url] = create_engine(driver_url, pool_pre_ping=True, pool_size=5)
    return _engines[url]


def session() -> Session:
    return Session(engine())


def reset() -> None:
    """One transaction, so a visitor reading during a reset sees the old data or the new, never none."""
    nodes = sim.nodes()
    with engine().begin() as conn, Session(conn) as s:
        Base.metadata.drop_all(conn)
        Base.metadata.create_all(conn)
        s.execute(insert(Node), [{"id": i + 1, **n} for i, n in enumerate(nodes)])
        for i, node in enumerate(nodes):
            rt, ts = [], sim.START
            while ts <= sim.NOW:
                rt.append({"node_id": i + 1, "ts": ts, **sim.price(node, ts, "rt")})
                ts += sim.STEP
            da, ts = [], sim.START.replace(minute=0)
            while ts <= sim.NOW + timedelta(days=1):
                da.append({"node_id": i + 1, "ts": ts, **sim.price(node, ts, "da")})
                ts += timedelta(hours=1)
            s.execute(insert(RealTime), rt)
            s.execute(insert(DayAhead), da)
        s.flush()
