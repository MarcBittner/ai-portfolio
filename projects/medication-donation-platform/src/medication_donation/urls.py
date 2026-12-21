from django.urls import path

from . import views as v

urlpatterns = [
    path("", v.index),
    path("health", v.health),
    path("static/app.js", v.static_app),
    path("static/app.css", v.static_css),
    path("api/overview", v.overview),
    path("api/sample-donation", v.sample_donation),
    path("api/donations", v.donations),
    path("api/donations/<int:pk>/screen", v.donation_screen),
    path("api/donations/<int:pk>/lines/<int:line_id>/recertify", v.recertify_line),
    path("api/screen", v.screen_all),
    path("api/inventory/expiry", v.inventory_expiry),
    path("api/skus", v.skus),
    path("api/rules", v.rules_list),
    path("api/rules/evaluate", v.rules_evaluate),
    path("api/rules/<str:state>", v.rule_detail),
    path("api/partners/sync", v.partners_sync),
    path("api/partners/messages", v.partners_messages),
    path("api/audit", v.audit_list),
    path("api/audit/verify", v.audit_verify),
    path("api/reset", v.reset_demo),
]
