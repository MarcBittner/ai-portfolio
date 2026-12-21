from django.urls import path

from . import views

urlpatterns = [
    path("", views.index),
    path("health", views.health),
    path("api/state", views.state),
    path("api/book", views.book),
    path("api/gate", views.gate),
    path("api/plan", views.plan),
    path("api/move", views.move),
    path("api/reset", views.reset),
]
