from django.urls import path

from . import views

urlpatterns = [
    path("", views.index),
    path("health", views.health),
    path("api/sources", views.sources),
    path("api/ingest", views.ingest),
    path("api/enrich/<int:doc_id>", views.enrich_doc),
    path("api/docs", views.docs),
    path("api/docs/<int:doc_id>", views.doc),
    path("api/search", views.search_view),
    path("api/ask", views.ask_view),
    path("api/infra", views.infra),
    path("api/reset", views.reset_view),
]
