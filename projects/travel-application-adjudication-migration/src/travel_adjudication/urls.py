from django.urls import path

from . import views as v

urlpatterns = [
    path("", v.index),
    path("health", v.health),
    path("api/legacy", v.legacy_rows),
    path("api/ops/sync", v.ops_sync),
    path("api/ops/reconcile", v.ops_reconcile),
    path("api/ops/legacy-writes", v.ops_legacy_writes),
    path("api/ops/adjudicate-all", v.ops_adjudicate_all),
    path("api/ops/reset", v.ops_reset),
    path("api/contract-check", v.contract_check),
    path("api/<str:version>/openapi.json", v.openapi_doc),
    path("api/v1/applications", v.list_v1),
    path("api/v1/applications/<int:pk>", v.get_v1),
    path("api/v2/applications", v.list_v2),
    path("api/v2/applications/<int:pk>", v.get_v2),
    path("api/v2/applications/<int:pk>/adjudicate", v.adjudicate_v2),
]
