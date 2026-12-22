"""Builds real Django models at runtime from an ObjectType row and creates their tables with the schema editor."""

import re

from django.apps.registry import Apps
from django.db import connection, models, transaction

from .models import ObjectType

NAME = re.compile(r"^[a-z][a-z0-9_]{0,29}$")
FIELD_TYPES = {
    "text": lambda: models.CharField(max_length=200, blank=True, default=""),
    "integer": lambda: models.BigIntegerField(null=True),
    "boolean": lambda: models.BooleanField(default=False),
    "ip": lambda: models.GenericIPAddressField(null=True),
}
MAX_TYPES = 10
MAX_ROWS = 100


class SchemaError(Exception):
    pass


def model_for(object_type):
    # A private app registry per build keeps runtime models out of Django's global one.
    meta = type("Meta", (), {"app_label": "customobjects", "apps": Apps(), "db_table": f"co_{object_type.pk}_{object_type.name}"[:60]})
    attrs = {"__module__": __name__, "Meta": meta, "id": models.BigAutoField(primary_key=True)}
    attrs.update({name: FIELD_TYPES[kind]() for name, kind in object_type.fields.items()})
    return type(f"Custom{object_type.pk}", (models.Model,), attrs)


@transaction.atomic
def create_type(name, fields):
    name = name.replace("-", "_")
    if not NAME.match(name) or not isinstance(fields, dict) or not 1 <= len(fields) <= 8:
        raise SchemaError("name must be lower_snake_case and 1 to 8 fields are required")
    bad = [f for f, kind in fields.items() if not NAME.match(f) or f in ("id", "pk") or "__" in f or f.endswith("_") or kind not in FIELD_TYPES]
    if bad:
        raise SchemaError(f"invalid field: {bad[0]}")
    if ObjectType.objects.count() >= MAX_TYPES:
        raise SchemaError("demo limit of custom object types reached")
    if ObjectType.objects.filter(name=name).exists():
        raise SchemaError("a type with that name exists")
    object_type = ObjectType.objects.create(name=name, fields=fields)
    with connection.schema_editor() as editor:
        editor.create_model(model_for(object_type))
    return object_type


def add_row(object_type, data):
    model = model_for(object_type)
    if model.objects.count() >= MAX_ROWS:
        raise SchemaError("demo row limit reached")
    unknown = set(data) - set(object_type.fields)
    if unknown:
        raise SchemaError(f"unknown field: {sorted(unknown)[0]}")
    row = model(**data)
    row.full_clean()
    row.save()
    return model.objects.values().get(pk=row.pk)


def rows(object_type):
    return list(model_for(object_type).objects.order_by("pk").values()[:MAX_ROWS])
