from django.urls import path

from . import views

urlpatterns = [
    path("", views.index),
    path("health", views.health),
    path("api/racks/", views.RackList.as_view()),
    path("api/device-types/", views.device_types),
    path("api/devices/", views.devices),
    path("api/devices/<int:pk>/move/", views.move),
    path("api/prefixes/", views.PrefixList.as_view()),
    path("api/prefixes/<int:pk>/allocate/", views.allocate),
    path("api/changes/", views.ChangeList.as_view()),
    path("api/webhook-deliveries/", views.DeliveryList.as_view()),
    path("api/receiver/", views.receiver),
    path("api/receiver/fail-next/", views.fail_next),
    path("api/reports/", views.reports),
    path("api/reports/<int:pk>/", views.ReportDetail.as_view()),
    path("api/performance/orm/", views.orm_performance),
    path("api/performance/index/", views.index_performance),
    path("api/migration-check/", views.check_migration),
]
