"""One data layer used by both the REST routes and the GraphQL resolvers, so the two interfaces cannot drift."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from .models import PRIORITIES, STATUSES, TASK_TYPES, Assignee, Property, Task

PRIORITY_RANK = {"urgent": 0, "normal": 1, "low": 2}


class ValidationError(ValueError):
    pass


def list_tasks(s: Session, status: str | None = None, property_id: int | None = None, limit: int = 50, offset: int = 0, with_relations: bool = True) -> list[Task]:
    if status and status not in STATUSES:
        raise ValidationError(f"status must be one of {STATUSES}")
    q = select(Task).order_by(Task.id)
    if with_relations:
        q = q.options(joinedload(Task.property), joinedload(Task.assignee))
    if status:
        q = q.where(Task.status == status)
    if property_id:
        q = q.where(Task.property_id == property_id)
    limit = max(1, min(limit, 200))
    return list(s.scalars(q.limit(limit).offset(max(0, offset))).unique())


def list_properties(s: Session, eager: bool = True) -> list[Property]:
    q = select(Property).order_by(Property.name)
    if eager:
        q = q.options(selectinload(Property.tasks).joinedload(Task.assignee))
    return list(s.scalars(q))


def get_task(s: Session, task_id: int) -> Task | None:
    return s.get(Task, task_id)


def create_task(s: Session, data: dict) -> Task:
    title = str(data.get("title", "")).strip()
    if not title or len(title) > 160:
        raise ValidationError("title is required, 160 characters at most")
    typ = data.get("type", "maintenance")
    prio = data.get("priority", "normal")
    if typ not in TASK_TYPES:
        raise ValidationError(f"type must be one of {TASK_TYPES}")
    if prio not in PRIORITIES:
        raise ValidationError(f"priority must be one of {PRIORITIES}")
    if s.get(Property, data.get("property_id")) is None:
        raise ValidationError("property_id does not exist")
    if data.get("assignee_id") is not None and s.get(Assignee, data["assignee_id"]) is None:
        raise ValidationError("assignee_id does not exist")
    t = Task(property_id=data["property_id"], assignee_id=data.get("assignee_id"), type=typ, title=title, notes=str(data.get("notes", ""))[:2000], priority=prio)
    s.add(t)
    s.commit()
    return t


def update_task(s: Session, task_id: int, data: dict) -> Task | None:
    t = s.get(Task, task_id)
    if t is None:
        return None
    if "status" in data:
        if data["status"] not in STATUSES:
            raise ValidationError(f"status must be one of {STATUSES}")
        t.status = data["status"]
    if "priority" in data:
        if data["priority"] not in PRIORITIES:
            raise ValidationError(f"priority must be one of {PRIORITIES}")
        t.priority = data["priority"]
    if "assignee_id" in data:
        if data["assignee_id"] is not None and s.get(Assignee, data["assignee_id"]) is None:
            raise ValidationError("assignee_id does not exist")
        t.assignee_id = data["assignee_id"]
    s.commit()
    return t


def summary(s: Session) -> dict:
    rows = s.execute(select(Task.status, func.count()).group_by(Task.status)).all()
    return {"by_status": {k: n for k, n in rows}, "properties": s.scalar(select(func.count()).select_from(Property)), "assignees": s.scalar(select(func.count()).select_from(Assignee))}


def task_dict(t: Task) -> dict:
    return {"id": t.id, "title": t.title, "type": t.type, "status": t.status, "priority": t.priority, "notes": t.notes, "due": t.due.date().isoformat() if t.due else None,
            "property": {"id": t.property.id, "name": t.property.name}, "assignee": {"id": t.assignee.id, "name": t.assignee.name} if t.assignee else None}
