from django.urls import path

from . import views

urlpatterns = [
    path("", views.page),
    path("health", views.health),
    path("api/rules", views.rule_list),
    path("api/screen", views.screen),
    path("api/applicants/<str:ref>", views.applicant),
    path("api/queries", views.queries),
    path("<str:name>", views.page),
]
