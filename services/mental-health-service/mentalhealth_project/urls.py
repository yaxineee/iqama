"""Public API under /api/v1/wellbeing/ (routed by the gateway); internal API under /internal/v1/ (service tokens only)."""
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from wellbeing.urls import internal_urlpatterns
from iqama_common.views import health

urlpatterns = [
    path("health/", health),
    path("api/v1/wellbeing/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/v1/wellbeing/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
    path("api/v1/wellbeing/", include("wellbeing.urls")),
    path("internal/v1/", include(internal_urlpatterns)),
]
