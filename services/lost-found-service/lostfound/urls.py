from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("reports", views.ReportViewSet, basename="report")
router.register("claims", views.ClaimViewSet, basename="claim")
urlpatterns = router.urls

internal_urlpatterns = [
    path("users/<int:user_id>/data/", views.InternalUserDataView.as_view()),
    path("stats/", views.InternalStatsView.as_view()),
]
