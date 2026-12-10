from django.urls import path, re_path

from rxdesk import views

urlpatterns = [
    path("health", views.health),
    path("api/pharmacies", views.pharmacies),
    path("api/claims", views.claims),
    path("api/claims/<str:ref>/work", views.work),
    path("api/claims/<str:ref>/check", views.check),
    path("api/claims/<str:ref>/approve", views.approve),
    path("api/reset", views.reset),
    path("api/eval", views.eval_report),
    path("", views.spa),
    re_path(r"^(?P<path>(assets/.+|favicon\.svg))$", views.spa),
]
