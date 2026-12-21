from django.urls import path

from . import views

urlpatterns = [
    path("customers", views.customers),
    path("invoices", views.invoices),
    path("billing-runs", views.billing_runs),
    path("payments/webhook", views.payment_webhook),
    path("customers/<str:account_no>/plan", views.switch_plan),
    path("reset", views.reset),
]
