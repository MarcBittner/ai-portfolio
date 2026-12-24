from django.urls import path

from . import views

handler404 = views.not_found

urlpatterns = [
    path("health", views.health),
    path("api/desk", views.desk_view),
    path("api/cases", views.own_case),
    path("api/cases/<int:case_id>", views.case_view),
    path("api/cases/<int:case_id>/check", views.check),
    path("api/cases/<int:case_id>/link", views.link),
    path("api/payee/<str:token>", views.payee),
    path("api/release", views.release),
    path("api/reset", views.reset),
    path("api/v1/release", views.release_api),
    path("payee/<str:token>", views.page),
    path("", views.page),
]
