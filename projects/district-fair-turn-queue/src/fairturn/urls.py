from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("static/<str:name>", views.static, name="static"),
    path("health", views.health, name="health"),
    path("api/info", views.info, name="info"),
    path("api/runs", views.runs, name="runs"),
    path("api/runs/<str:token>", views.run, name="run"),
    path("api/audit", views.audit_json, name="audit"),
    path("api/audit.md", views.audit_file, name="audit_file"),
    path("api/reset", views.reset, name="reset"),
    path("graphql", views.graphql, name="graphql"),
]
