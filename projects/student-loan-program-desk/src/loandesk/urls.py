from django.urls import path, re_path

from . import views

urlpatterns = [
    path("health", views.health),
    path("api/state", views.state),
    path("api/reset", views.reset),
    path("api/report.csv", views.report_csv),
    path("api/applications/<str:ref>/decide", views.decide),
    path("api/applications/<str:ref>/review", views.review),
    re_path(r"^api/applications/(?P<ref>[\w-]+)/(?P<name>accept|self-certify|final-disclosure|disburse)$", views.step),
    path("api/loans/<str:ref>/payments", views.payment),
    path("api/loans/<str:ref>/forbearance", views.forbearance),
    path("api/loans/<str:ref>/calls", views.call),
    path("api/programs/<slug:code>/preview", views.preview),
    path("api/programs/<slug:code>/publish", views.publish),
    re_path(r"^(?P<path>(?!api/).*)$", views.frontend),
]
