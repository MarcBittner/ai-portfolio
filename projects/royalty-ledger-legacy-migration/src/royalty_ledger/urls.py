from django.urls import path

from . import views as v

urlpatterns = [
    path("", v.index),
    path("health", v.health),
    path("api/legacy", v.legacy_rows),
    path("api/ops/sync", v.ops_sync),
    path("api/ops/reconcile", v.ops_reconcile),
    path("api/ops/legacy-writes", v.ops_legacy_writes),
    path("api/ops/allocate", v.ops_allocate),
    path("api/ops/parity", v.ops_parity),
    path("api/ops/scale", v.ops_scale),
    path("api/ops/reset", v.ops_reset),
    path("api/contract-check", v.contract_check),
    path("api/<str:version>/openapi.json", v.openapi_doc),
    path("api/v1/statements", v.list_v1),
    path("api/v1/statements/<int:pk>", v.get_v1),
    path("api/v2/statements", v.list_v2),
    path("api/v2/statements/<int:pk>", v.get_v2),
]
