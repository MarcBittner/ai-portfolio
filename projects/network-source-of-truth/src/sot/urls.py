from importlib import import_module

from django.conf import settings
from django.urls import include, path

urlpatterns = [path("", include("dcim.urls"))]
urlpatterns += [path(f"api/plugins/{name}/", include(import_module(f"{name}.urls"))) for name in settings.PLUGINS]
