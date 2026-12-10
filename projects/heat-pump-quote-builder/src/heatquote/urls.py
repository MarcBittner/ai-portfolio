from django.urls import path

from . import views

urlpatterns = [
    path("", views.index),
    path("app.js", views.app_js),
    path("health", views.health),
    path("api/config", views.config),
    path("api/read", views.read_notes),
    path("api/quote", views.make_quote),
    path("api/book", views.book),
    path("api/board", views.board),
    path("api/eval", views.eval_report),
]
