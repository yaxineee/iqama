from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

# Mounted at /api/v1/events/ : /api/v1/events/, /api/v1/events/{id}/register/, …
router = SimpleRouter()
router.register("", views.EventViewSet, basename="event")
urlpatterns = router.urls

internal_urlpatterns = [
    path("users/<int:user_id>/data/", views.InternalUserDataView.as_view()),
    path("stats/", views.InternalStatsView.as_view()),
]
