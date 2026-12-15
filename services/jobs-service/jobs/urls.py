from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("offers", views.JobOfferViewSet, basename="offer")
router.register("applications", views.ApplicationViewSet, basename="application")
urlpatterns = router.urls

internal_urlpatterns = [
    path("users/<int:user_id>/data/", views.InternalUserDataView.as_view()),
    path("stats/", views.InternalStatsView.as_view()),
]
