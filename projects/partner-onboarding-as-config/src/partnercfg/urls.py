from django.urls import path

from . import views

urlpatterns = [
    path("", views.index),
    path("health", views.health),
    path("api/partners", views.partners),
    path("api/run", views.run),
    path("api/propose", views.propose),
    path("api/prompts", views.prompts),
    path("api/promote", views.promote),
]
