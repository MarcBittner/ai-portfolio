from django.urls import path

from . import views

urlpatterns = [
    path("health", views.health),
    path("api/nights", views.start),
    path("api/nights/<uuid:night_id>", views.one),
    path("api/nights/<uuid:night_id>/<slug:what>", views.act),
]
