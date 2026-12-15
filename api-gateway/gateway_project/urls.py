from django.urls import path, re_path

from gateway import proxy, views
from iqama_common.views import health

urlpatterns = [
    path("health/", health),
    path("api/v1/system/status/", views.PlatformStatusView.as_view()),
    path("api/v1/system/services/", views.ServiceCatalogueView.as_view()),
    path("api/v1/system/stats/", views.StatisticsView.as_view()),
    re_path(r"^api/v1/(?P<prefix>[a-z-]+)/(?P<rest>.*)$", proxy.proxy),
    re_path(r"^(?P<path>(?!api/|internal/).*)$", views.frontend),
]
