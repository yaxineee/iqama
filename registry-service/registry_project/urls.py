from django.urls import include, path

from iqama_common.views import health

urlpatterns = [
    path("health/", health),
    path("api/v1/registry/", include("registry.urls")),
]
