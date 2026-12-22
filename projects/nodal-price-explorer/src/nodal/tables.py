from datetime import datetime

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Node(Base):
    __tablename__ = "nodes"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(16), unique=True)
    kind: Mapped[str] = mapped_column(String(8))
    zone: Mapped[str] = mapped_column(String(8))
    x: Mapped[float]
    y: Mapped[float]


class PriceColumns:
    # (node_id, ts) primary key is the index both the snapshot and the series queries use.
    node_id: Mapped[int] = mapped_column(ForeignKey("nodes.id"), primary_key=True)
    ts: Mapped[datetime] = mapped_column(primary_key=True, index=True)
    lmp: Mapped[float]
    energy: Mapped[float]
    congestion: Mapped[float]
    loss: Mapped[float]


class RealTime(PriceColumns, Base):
    __tablename__ = "rt_prices"


class DayAhead(PriceColumns, Base):
    __tablename__ = "da_prices"


class Rejected(Base):
    __tablename__ = "rejected_readings"
    id: Mapped[int] = mapped_column(primary_key=True)
    ts: Mapped[datetime]
    node_code: Mapped[str] = mapped_column(String(16))
    reason: Mapped[str] = mapped_column(String(200))
