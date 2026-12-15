"""Public API under /api/v1/events/ (routed by the gateway); internal API under /internal/v1/ (service tokens only)."""
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from events.urls import internal_urlpatterns
from iqama_common.views import health

urlpatterns = [
    path("health/", health),
    path("api/v1/events/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/v1/events/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
    path("api/v1/events/", include("events.urls")),
    path("internal/v1/", include(internal_urlpatterns)),
]
