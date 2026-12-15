from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from accounts.urls import internal_urlpatterns
from iqama_common.views import health

urlpatterns = [
    path("health/", health),
    path("api/v1/", include("accounts.urls")),
    path("api/v1/auth/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/v1/auth/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
    path("internal/v1/", include(internal_urlpatterns)),
]
