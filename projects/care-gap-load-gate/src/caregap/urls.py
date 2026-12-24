from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("load/", views.load, name="load"),
    path("batch/<int:batch_id>/", views.batch, name="batch"),
    path("batch/<int:batch_id>/resolve/", views.resolve, name="resolve"),
    path("practice/<int:practice_id>/", views.practice, name="practice"),
    path("speed/", views.speed, name="speed"),
    path("reset/", views.reset, name="reset"),
    path("health", views.health),
    path("metrics", views.metrics),
]
