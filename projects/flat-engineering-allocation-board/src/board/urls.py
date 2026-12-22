from django.urls import path

from board import views

urlpatterns = [
    path("health", views.health),
    path("api/board", views.board),
    path("api/forecast", views.forecast),
    path("api/changes", views.changes),
    path("api/note", views.note),
    path("api/decisions", views.decisions),
    path("api/reset", views.reset),
]
