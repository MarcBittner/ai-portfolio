from django.urls import path

from . import views

urlpatterns = [path("types/", views.types), path("objects/<slug:name>/", views.objects)]
