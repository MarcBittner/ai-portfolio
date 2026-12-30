"""One row for each visitor: published rules, decisions and pasted figures. SQLite through SQLAlchemy."""
import os
import time

from sqlalchemy import JSON, Float, String, Text, create_engine, delete, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

KEEP = 300


class Base(DeclarativeBase):
    pass


class Workspace(Base):
    __tablename__ = "workspace"
    visitor: Mapped[str] = mapped_column(String(64), primary_key=True)
    updated: Mapped[float] = mapped_column(Float, default=0.0)
    rules: Mapped[dict] = mapped_column(JSON, default=dict)
    decisions: Mapped[dict] = mapped_column(JSON, default=dict)
    csv: Mapped[str] = mapped_column(Text, default="")


engine = create_engine("sqlite:///" + os.environ.get("WATCH_DB", "/tmp/merchantwatch.db"))
Base.metadata.create_all(engine)


def load(visitor):
    with Session(engine) as session:
        row = session.get(Workspace, visitor)
        if row is None:
            return {"rules": {}, "decisions": {}, "csv": ""}
        return {"rules": dict(row.rules), "decisions": dict(row.decisions), "csv": row.csv}


def save(visitor, **changes):
    with Session(engine) as session:
        row = session.get(Workspace, visitor) or Workspace(visitor=visitor, rules={}, decisions={}, csv="")
        for name, value in changes.items():
            setattr(row, name, value)
        row.updated = time.time()
        session.add(row)
        session.flush()
        old = select(Workspace.visitor).order_by(Workspace.updated.desc()).offset(KEEP)
        session.execute(delete(Workspace).where(Workspace.visitor.in_(old)))
        session.commit()


def clear(visitor):
    with Session(engine) as session:
        session.execute(delete(Workspace).where(Workspace.visitor == visitor))
        session.commit()
