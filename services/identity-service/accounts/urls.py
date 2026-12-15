from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("users", views.AdminUserViewSet, basename="admin-users")

urlpatterns = [
    path("auth/register/", views.RegisterStudentView.as_view(), name="register"),
    path("auth/register/employer/", views.RegisterEmployerView.as_view(), name="register-employer"),
    path("auth/login/", views.LoginView.as_view(), name="login"),
    path("auth/refresh/", views.RefreshView.as_view(), name="refresh"),
    path("auth/logout/", views.LogoutView.as_view(), name="logout"),
    path("users/me/", views.MeView.as_view(), name="me"),
    path("users/me/password/", views.ChangePasswordView.as_view(), name="change-password"),
    *router.urls,
]

internal_urlpatterns = [
    path("users/lookup/", views.InternalUserLookupView.as_view()),
    path("stats/", views.InternalStatsView.as_view()),
]
