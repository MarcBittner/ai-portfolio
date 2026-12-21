from django.urls import path

from core import views

urlpatterns = [
    path("", views.index),
    path("health", views.health),
    path("api/interviews", views.interviews),
    path("api/extract", views.extract),
    path("api/score", views.score),
    path("api/brief", views.brief),
    path("api/log", views.log),
]
