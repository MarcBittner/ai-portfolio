from __future__ import annotations

import datetime as dt
import threading

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

TASK_TYPES = ("cleaning", "inspection", "maintenance", "restock", "guest_request")
STATUSES = ("open", "in_progress", "done")
PRIORITIES = ("low", "normal", "urgent")


class Base(DeclarativeBase):
    pass


class Property(Base):
    __tablename__ = "properties"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    city: Mapped[str] = mapped_column(String(60))
    bedrooms: Mapped[int]
    tasks: Mapped[list[Task]] = relationship(back_populates="property", order_by="Task.id")


class Assignee(Base):
    __tablename__ = "assignees"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    kind: Mapped[str] = mapped_column(String(20))
    tasks: Mapped[list[Task]] = relationship(back_populates="assignee")


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (Index("ix_tasks_status_priority", "status", "priority"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    property_id: Mapped[int] = mapped_column(ForeignKey("properties.id"), index=True)
    assignee_id: Mapped[int | None] = mapped_column(ForeignKey("assignees.id"), index=True)
    type: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(160))
    notes: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="open")
    priority: Mapped[str] = mapped_column(String(10), default="normal")
    due: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)
    property: Mapped[Property] = relationship(back_populates="tasks")
    assignee: Mapped[Assignee | None] = relationship(back_populates="tasks")


_local = threading.local()


@event.listens_for(Engine, "before_cursor_execute")
def _count(conn, cursor, statement, parameters, context, executemany):
    _local.n = getattr(_local, "n", 0) + 1


def reset_query_count() -> None:
    _local.n = 0


def query_count() -> int:
    return getattr(_local, "n", 0)
