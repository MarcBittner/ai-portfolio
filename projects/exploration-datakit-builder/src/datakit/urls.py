from django.urls import path

from . import views

urlpatterns = [
    path("health", views.health),
    path("api/state", views.get_state),
    path("api/files/<slug:slug>/load", views.load),
    path("api/held/<int:pk>/fix", views.fix),
    path("api/reset", views.reset),
    path("api/datakit", views.datakit),
    path("api/datakit.zip", views.datakit, {"download": True}),
    path("api/ask", views.post_ask),
    path("api/notes", views.search),
]
