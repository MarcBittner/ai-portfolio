import uuid

from django.db import models


class Workspace(models.Model):
    """One browser's own copy of the sample store, so that visitors do not change each other's prices."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    seen = models.DateTimeField(auto_now=True, db_index=True)


class Vendor(models.Model):
    workspace = models.ForeignKey(Workspace, models.CASCADE, related_name="vendors")
    key = models.CharField(max_length=40)
    name = models.CharField(max_length=80)
    markup = models.DecimalField(max_digits=5, decimal_places=2)
    sales = models.JSONField(default=dict)
    saved_cost = models.CharField(max_length=200)
    saved_basis = models.JSONField(default=dict)
    # Goes up with every load and undo. A load names the version it was checked against.
    version = models.PositiveIntegerField(default=1)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["workspace", "key"], name="one_vendor_per_workspace")]


class Product(models.Model):
    vendor = models.ForeignKey(Vendor, models.CASCADE, related_name="products")
    sku = models.CharField(max_length=40)
    name = models.CharField(max_length=200)
    collection = models.CharField(max_length=80)
    cost = models.DecimalField(max_digits=10, decimal_places=2)
    freight = models.DecimalField(max_digits=8, decimal_places=2)
    map = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    units30 = models.PositiveIntegerField(default=0)
    selling = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["vendor", "sku"], name="one_sku_per_vendor"),
            models.CheckConstraint(condition=models.Q(cost__gt=0, price__gt=0), name="money_is_positive"),
        ]


class Load(models.Model):
    vendor = models.ForeignKey(Vendor, models.CASCADE, related_name="loads")
    # Chosen by the browser: the same button pressed twice sends the same key and loads once.
    key = models.UUIDField()
    file_id = models.CharField(max_length=40)
    file_name = models.CharField(max_length=200)
    at = models.DateTimeField(auto_now_add=True)
    prices = models.PositiveIntegerField()
    costs = models.PositiveIntegerField()
    stopped = models.PositiveIntegerField()
    held = models.PositiveIntegerField()
    saved_cost_before = models.CharField(max_length=200)
    saved_basis_before = models.JSONField(default=dict)
    undone = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["vendor", "key"], name="one_load_per_key")]


class PriceChange(models.Model):
    """What a product was before a load touched it, and what it became."""

    load = models.ForeignKey(Load, models.CASCADE, related_name="changes")
    product = models.ForeignKey(Product, models.CASCADE, related_name="changes")
    old_cost = models.DecimalField(max_digits=10, decimal_places=2)
    new_cost = models.DecimalField(max_digits=10, decimal_places=2)
    old_map = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    new_map = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    old_price = models.DecimalField(max_digits=10, decimal_places=2)
    new_price = models.DecimalField(max_digits=10, decimal_places=2)
    old_selling = models.BooleanField()
    new_selling = models.BooleanField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["load", "product"], name="one_change_per_load")]
