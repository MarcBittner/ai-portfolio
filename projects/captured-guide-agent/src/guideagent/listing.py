"""The guide library endpoint, written twice: the way it is usually first written, and the way it should ship."""

from __future__ import annotations

import random
import time

from django.core.cache import cache
from django.db import connection, transaction
from django.db.models import Count, OuterRef, Q, Subquery
from django.test.utils import CaptureQueriesContext

from .guides import GUIDES
from .library.models import Author, Document, DocumentStep, View

PAGE = 50
QUERY_BUDGET = 2
CACHE_KEY = "library:page1"


def seed() -> None:
    tables = connection.introspection.table_names()
    with connection.schema_editor() as editor:
        for model in (Author, Document, DocumentStep, View):
            if model._meta.db_table not in tables:
                editor.create_model(model)
    if Document.objects.exists():
        return
    rnd = random.Random(7)
    titles = [g.title for g in GUIDES.values()]
    with transaction.atomic():
        authors = Author.objects.bulk_create([Author(name=f"Author {i}") for i in range(1, 21)])
        docs = Document.objects.bulk_create(
            [Document(title=f"{titles[i % len(titles)]} #{i}", author=authors[i % 20], updated=i) for i in range(400)]
        )
        DocumentStep.objects.bulk_create([DocumentStep(document=d, position=p, text=f"Step {p}") for d in docs for p in range(1, rnd.randint(4, 9))])
        View.objects.bulk_create([View(document=d, completed=rnd.random() < 0.7) for d in docs for _ in range(rnd.randint(0, 30))])


def _row(doc, author: str, steps: int, views: int, completed: int) -> dict:
    return {"id": doc.id, "title": doc.title, "author": author, "steps": steps, "views": views, "completed": completed}


def naive() -> list[dict]:
    out = []
    for doc in Document.objects.order_by("-updated")[:PAGE]:
        out.append(_row(doc, doc.author.name, doc.steps.count(), doc.views.count(), doc.views.filter(completed=True).count()))
    return out


def tuned() -> list[dict]:
    docs = list(Document.objects.select_related("author").order_by("-updated")[:PAGE])
    ids = [d.id for d in docs]
    # One grouped query for all counts; joining steps and views in the same query would multiply the rows.
    steps = DocumentStep.objects.filter(document=OuterRef("pk")).values("document").annotate(n=Count("id")).values("n")
    stats = {
        r["id"]: r
        for r in Document.objects.filter(id__in=ids)
        .annotate(step_count=Subquery(steps), view_count=Count("views"), done_count=Count("views", filter=Q(views__completed=True)))
        .values("id", "step_count", "view_count", "done_count")
    }
    return [_row(d, d.author.name, stats[d.id]["step_count"] or 0, stats[d.id]["view_count"], stats[d.id]["done_count"]) for d in docs]


def cached() -> list[dict]:
    rows = cache.get(CACHE_KEY)
    if rows is None:
        rows = tuned()
        cache.set(CACHE_KEY, rows, 30)
    return rows


PLANS = {"naive": naive, "tuned": tuned, "cached": cached}


def measure(plan: str) -> dict:
    fn = PLANS[plan]
    if plan == "cached":
        cached()
    with CaptureQueriesContext(connection) as ctx:
        start = time.perf_counter()
        rows = fn()
        ms = (time.perf_counter() - start) * 1000
    return {"plan": plan, "queries": len(ctx.captured_queries), "ms": round(ms, 1), "rows": rows, "within_budget": len(ctx.captured_queries) <= QUERY_BUDGET}


def compare() -> dict:
    runs = {name: measure(name) for name in PLANS}
    same = runs["naive"]["rows"] == runs["tuned"]["rows"] == runs["cached"]["rows"]
    return {
        "page_size": PAGE,
        "query_budget": QUERY_BUDGET,
        "same_response": same,
        "plans": [{k: v for k, v in r.items() if k != "rows"} for r in runs.values()],
        "sample": runs["tuned"]["rows"][:5],
    }
