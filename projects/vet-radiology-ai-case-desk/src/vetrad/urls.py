from django.urls import path, re_path

from vetrad import views

urlpatterns = [
    path("health", views.health),
    path("api/practices", views.practices),
    path("api/studies", views.studies),
    path("api/studies/<str:ref>/work", views.work),
    path("api/studies/<str:ref>/check", views.check),
    path("api/studies/<str:ref>/approve", views.approve),
    path("api/reset", views.reset),
    path("api/eval", views.eval_report),
    path("", views.spa),
    re_path(r"^(?P<path>(assets/.+|favicon\.svg))$", views.spa),
]
