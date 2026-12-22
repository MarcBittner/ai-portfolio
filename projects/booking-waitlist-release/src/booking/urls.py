from django.urls import path

from . import views

urlpatterns = [
    path("", views.index),
    path("health", views.health),
    path("api/reset", views.reset),
    path("api/<release>/sessions", views.sessions),
    path("api/<release>/sessions/<int:session_id>/bookings", views.create_booking),
    path("api/<release>/bookings/<int:booking_id>/cancel", views.cancel_booking),
]
