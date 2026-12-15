from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("categories", views.CategoryViewSet, basename="category")
router.register("resources", views.ResourceViewSet, basename="resource")
router.register("supporters", views.SupporterViewSet, basename="supporter")
router.register("support-requests", views.SupportRequestViewSet, basename="support-request")
urlpatterns = router.urls

internal_urlpatterns = [
    path("users/<int:user_id>/data/", views.InternalUserDataView.as_view()),
    path("stats/", views.InternalStatsView.as_view()),
]
