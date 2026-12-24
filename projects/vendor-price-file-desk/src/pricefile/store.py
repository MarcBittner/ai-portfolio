"""The only code that writes prices. A load is one transaction: everything in it lands, or nothing does."""

import uuid
from collections.abc import Callable
from dataclasses import dataclass

from django.db import connection, transaction

from . import sample
from .engine import Check, Row, Saved, Terms
from .engine import Product as Item
from .models import Load, Product, Vendor, Workspace

MAX_WORKSPACES = 60


class Conflict(Exception):
    """The request was right when it was made, but the store has moved on."""


def ensure(workspace: uuid.UUID) -> None:
    """Gives a browser its sample store the first time it is seen, and drops the ones longest unused."""
    if Workspace.objects.filter(id=workspace, vendors__isnull=False).exists():
        Workspace.objects.get(id=workspace).save(update_fields=["seen"])
        return
    with transaction.atomic(), connection.cursor() as c:
        # Two tabs may open at once: the second waits here, then finds the store already made.
        c.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", [str(workspace)])
        if Workspace.objects.filter(id=workspace).exists():
            return
        space = Workspace.objects.create(id=workspace)
        for v in sample.vendors().values():
            vendor = Vendor.objects.create(
                workspace=space, key=v.key, name=v.name, markup=v.terms.markup, sales=v.terms.sales,
                saved_cost=v.saved_cost, saved_basis=v.saved_basis)
            Product.objects.bulk_create([
                Product(vendor=vendor, sku=p.sku, name=p.name, collection=p.collection, cost=p.cost,
                        freight=p.freight, map=p.map, price=p.price, units30=p.units30) for p in v.products])
    old = list(Workspace.objects.order_by("-seen").values_list("id", flat=True)[MAX_WORKSPACES:])
    if old:
        Workspace.objects.filter(id__in=old).delete()


def reset(workspace: uuid.UUID) -> None:
    Workspace.objects.filter(id=workspace).delete()
    ensure(workspace)


@dataclass(frozen=True)
class Shelf:
    vendor: Vendor
    items: list[Item]
    terms: Terms
    saved: Saved
    collections: list[str]


def shelf(vendor: Vendor) -> Shelf:
    items = [
        Item(p.sku, p.name, p.collection, p.cost, p.freight, p.map, p.price, p.units30)
        for p in vendor.products.filter(selling=True).order_by("id")
    ]
    names = sorted(vendor.products.values_list("collection", flat=True).distinct())
    return Shelf(vendor, items, Terms(vendor.markup, vendor.sales), Saved(vendor.saved_cost, vendor.saved_basis), names)


def _vendor(workspace: uuid.UUID, key: str) -> Vendor:
    """Locks the vendor until the transaction ends, so two loads cannot interleave."""
    return Vendor.objects.select_for_update().get(workspace_id=workspace, key=key)


def _writes(rows: list[Row]) -> list[Row]:
    return [r for r in rows if r.state in ("change", "stop")]


@transaction.atomic
def load(
    workspace: uuid.UUID, vendor_key: str, version: int, key: uuid.UUID, file_id: str, file_name: str,
    checked: Callable[[Shelf], Check],
) -> Load:
    vendor = _vendor(workspace, vendor_key)
    again = vendor.loads.filter(key=key).first()
    if again:
        return again
    if vendor.version != version:
        raise Conflict("Prices for this vendor changed after you opened this page. Look at the new check, then load.")
    result = checked(shelf(vendor))
    if not result.ready:
        raise Conflict("A question about this file is still open, so nothing was loaded.")
    rows = _writes(result.rows)
    if not rows:
        raise Conflict("There is nothing to load: every price already matches this file.")
    s = result.summary
    done = Load.objects.create(
        vendor=vendor, key=key, file_id=file_id, file_name=file_name[:200], prices=s.up + s.down,
        costs=s.up + s.down + s.cost_only, stopped=s.stop, held=s.held, saved_cost_before=vendor.saved_cost,
        saved_basis_before=vendor.saved_basis)
    params = [[r.sku for r in rows], [r.cost for r in rows], [r.map for r in rows], [r.price for r in rows],
              [r.state != "stop" for r in rows]]
    with connection.cursor() as c:
        c.execute(
            """
            WITH incoming AS (
                SELECT * FROM unnest(%s::text[], %s::numeric[], %s::numeric[], %s::numeric[], %s::bool[])
                    AS t(sku, cost, map, price, selling)
            ), before AS (
                INSERT INTO pricefile_pricechange (load_id, product_id, old_cost, new_cost, old_map, new_map,
                                                   old_price, new_price, old_selling, new_selling)
                SELECT %s, p.id, p.cost, i.cost, p.map, i.map, p.price, i.price, p.selling, i.selling
                FROM pricefile_product p JOIN incoming i ON i.sku = p.sku
                WHERE p.vendor_id = %s
            )
            UPDATE pricefile_product p
            SET cost = i.cost, map = i.map, price = i.price, selling = i.selling
            FROM incoming i
            WHERE p.vendor_id = %s AND p.sku = i.sku
            """,
            [*params, done.pk, vendor.pk, vendor.pk])
        if c.rowcount != len(rows):
            raise RuntimeError(f"{c.rowcount} of {len(rows)} products were written")
    for q in result.questions:
        if q.id == "cost":
            vendor.saved_cost = str(q.answer)
        elif q.id == "carton" and isinstance(q.answer, dict):
            vendor.saved_basis = {**vendor.saved_basis, **q.answer}
    vendor.version += 1
    vendor.save()
    return done


@transaction.atomic
def undo(workspace: uuid.UUID, vendor_key: str, load_id: int) -> Load:
    vendor = _vendor(workspace, vendor_key)
    last = vendor.loads.filter(undone=False).order_by("-id").first()
    if last is None or last.pk != load_id:
        raise Conflict("Only the latest load can be undone, and this one no longer is.")
    with connection.cursor() as c:
        c.execute(
            """
            UPDATE pricefile_product p
            SET cost = h.old_cost, map = h.old_map, price = h.old_price, selling = h.old_selling
            FROM pricefile_pricechange h
            WHERE h.load_id = %s AND p.id = h.product_id
            """,
            [last.pk])
    vendor.saved_cost, vendor.saved_basis = last.saved_cost_before, last.saved_basis_before
    vendor.version += 1
    vendor.save()
    last.undone = True
    last.save(update_fields=["undone"])
    return last
