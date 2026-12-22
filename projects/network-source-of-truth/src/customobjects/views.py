from django.core.exceptions import ValidationError
from django.db import DatabaseError
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view
from rest_framework.response import Response

from . import dynamic
from .models import ObjectType


def describe(t):
    return {"name": t.name, "fields": t.fields, "table": dynamic.model_for(t)._meta.db_table}


@api_view(["GET", "POST"])
def types(request):
    if request.method == "GET":
        return Response([describe(t) for t in ObjectType.objects.order_by("pk")])
    try:
        created = dynamic.create_type(str(request.data.get("name", "")), request.data.get("fields"))
    except dynamic.SchemaError as err:
        return Response({"error": str(err)}, status=409)
    except (DatabaseError, TypeError):
        return Response({"error": "could not create that type"}, status=400)
    return Response(describe(created), status=201)


@api_view(["GET", "POST"])
def objects(request, name):
    object_type = get_object_or_404(ObjectType, name=name.replace("-", "_"))
    if request.method == "GET":
        return Response(dynamic.rows(object_type))
    try:
        return Response(dynamic.add_row(object_type, dict(request.data)), status=201)
    except dynamic.SchemaError as err:
        return Response({"error": str(err)}, status=409)
    except (ValidationError, DatabaseError, TypeError, ValueError):
        return Response({"error": "invalid value"}, status=400)
