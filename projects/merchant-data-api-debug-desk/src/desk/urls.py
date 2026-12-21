from django.urls import path

from . import views

urlpatterns = [
    path("", views.home),
    path("health", views.health),
    path("api/v1/transactions", views.transactions),
    path("api/v1/export/daily", views.export_daily),
    path("demo/paging", views.paging),
    path("demo/debug", views.debug),
    path("demo/summary", views.export_summary),
]
