from django.urls import path, re_path

from . import views

urlpatterns = [
    path("health", views.health),
    path("api/board", views.board),
    path("api/applications", views.applications),
    path("api/applications/<int:app_id>", views.application),
    path("api/applications/<int:app_id>/offer", views.choose),
    path("api/applications/<int:app_id>/documents/<int:stipulation_id>", views.receive),
    path("api/applications/<int:app_id>/fund", views.fund),
    path("api/reset", views.reset),
    re_path(r"^(?P<path>(assets/[\w.-]+)?)$", views.web),
]
