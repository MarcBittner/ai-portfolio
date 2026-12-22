from django.urls import path

from . import views as v

urlpatterns = [
    path("", v.index),
    path("health", v.health),
    path("api/legacy", v.legacy),
    path("api/verify", v.verify),
    path("api/query-plan", v.query_plan),
    *[path(f"api/ops/{name}", v.op(fn)) for name, fn in v.OPS.items()],
]
