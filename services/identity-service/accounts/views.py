import logging

from django.conf import settings
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema
from rest_framework import filters, generics, mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from iqama_common.exceptions import BusinessRuleError, ServiceUnavailable
from iqama_common.permissions import IsAdmin, IsInternalService
from iqama_common.registry import call_service
from iqama_common.service_auth import ServiceTokenAuthentication

from .models import Role, User
from .serializers import (
    AdminUserCreateSerializer,
    ChangePasswordSerializer,
    EmployerRegistrationSerializer,
    LoginSerializer,
    LogoutSerializer,
    ProfileSerializer,
    RefreshSerializer,
    StudentRegistrationSerializer,
    UserSerializer,
)

logger = logging.getLogger(__name__)


class IsActiveUser(permissions.BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and getattr(request.user, "role", None))


# --------------------------------------------------------------------- auth
class RegisterStudentView(generics.CreateAPIView):
    """POST /api/v1/auth/register/ — public."""

    serializer_class = StudentRegistrationSerializer
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class RegisterEmployerView(RegisterStudentView):
    """POST /api/v1/auth/register/employer/ — public (extension: local businesses)."""

    serializer_class = EmployerRegistrationSerializer


class LoginView(TokenObtainPairView):
    """POST /api/v1/auth/login/ — returns {access, refresh, user}."""

    serializer_class = LoginSerializer
    authentication_classes = []


class RefreshView(TokenRefreshView):
    serializer_class = RefreshSerializer
    authentication_classes = []


class LogoutView(APIView):
    """POST /api/v1/auth/logout/ — blacklists the refresh token (UC-USR-02)."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    @extend_schema(request=LogoutSerializer, responses={204: None})
    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            RefreshToken(serializer.validated_data["refresh"]).blacklist()
        except TokenError:
            pass  # already expired / blacklisted: the session is over anyway (2a)
        return Response(status=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------ profile
class MeView(generics.RetrieveUpdateAPIView):
    """GET/PATCH /api/v1/users/me/ (UC-USR-03)."""

    serializer_class = ProfileSerializer
    permission_classes = [IsActiveUser]
    http_method_names = ["get", "patch"]

    def get_object(self):
        return self.request.user


class ChangePasswordView(APIView):
    permission_classes = [IsActiveUser]

    @extend_schema(request=ChangePasswordSerializer, responses={204: None})
    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save()
        return Response(status=status.HTTP_204_NO_CONTENT)


# --------------------------------------------------------- administration
class AdminUserViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin,
                       mixins.DestroyModelMixin, viewsets.GenericViewSet):
    """UC-ADM-01: list/search/filter, create, suspend, reactivate, delete accounts."""

    queryset = User.objects.all()
    permission_classes = [IsAdmin]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["role", "is_active"]
    search_fields = ["email", "first_name", "last_name", "company_name", "student_number"]
    ordering_fields = ["date_joined", "email", "last_name"]

    def get_serializer_class(self):
        return AdminUserCreateSerializer if self.action == "create" else UserSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)

    def _guard_self(self, user):
        if user.pk == self.request.user.pk:
            raise BusinessRuleError("You cannot suspend or delete your own account.")

    @action(detail=True, methods=["post"])
    def suspend(self, request, pk=None):
        user = self.get_object()
        self._guard_self(user)
        user.is_active = False
        user.save(update_fields=["is_active"])
        return Response(UserSerializer(user).data)

    @action(detail=True, methods=["post"])
    def reactivate(self, request, pk=None):
        user = self.get_object()
        user.is_active = True
        user.save(update_fields=["is_active"])
        return Response(UserSerializer(user).data)

    def destroy(self, request, *args, **kwargs):
        """Data-removal procedure: every service purges this user's data, then the account is deleted.

        There is no distributed transaction: if one service cannot be reached the
        account is suspended (so it cannot be used) and the admin can retry later.
        """
        user = self.get_object()
        self._guard_self(user)
        results, failed = {}, []
        for service in settings.USER_DATA_SERVICES:
            try:
                response = call_service(service, "DELETE", f"/internal/v1/users/{user.pk}/data/")
                ok = response.status_code in (200, 204)
                results[service] = response.json() if response.status_code == 200 else {"status": response.status_code}
            except ServiceUnavailable as exc:
                ok = False
                results[service] = {"error": str(exc.detail)}
            if not ok:
                failed.append(service)
        if failed:
            user.is_active = False
            user.save(update_fields=["is_active"])
            logger.warning("Account %s purge incomplete: %s", user.pk, failed)
            return Response(
                {"error": {"code": "partial_failure",
                           "message": "Some services could not purge the user's data. The account was suspended; retry later.",
                           "details": {"failed_services": failed, "results": results}}},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        user.delete()
        return Response({"deleted": True, "results": results})


# ----------------------------------------------------------------- internal
class InternalUserLookupView(APIView):
    """GET /internal/v1/users/lookup/?email=… or ?id=… — used by other services only."""

    authentication_classes = [ServiceTokenAuthentication]
    permission_classes = [IsInternalService]

    def get(self, request):
        email, user_id = request.query_params.get("email"), request.query_params.get("id")
        if email:
            user = get_object_or_404(User, email__iexact=email)
        elif user_id:
            user = get_object_or_404(User, pk=user_id)
        else:
            raise BusinessRuleError("Provide 'email' or 'id'.")
        return Response({"id": user.pk, "email": user.email, "full_name": user.full_name,
                         "role": user.role, "is_active": user.is_active})


class InternalStatsView(APIView):
    authentication_classes = InternalUserLookupView.authentication_classes
    permission_classes = [IsInternalService]

    def get(self, request):
        counts = User.objects.aggregate(
            total=Count("id"),
            students=Count("id", filter=Q(role=Role.STUDENT)),
            admins=Count("id", filter=Q(role=Role.ADMIN)),
            employers=Count("id", filter=Q(role=Role.EMPLOYER)),
            suspended=Count("id", filter=Q(is_active=False)),
        )
        return Response({"service": "identity", "users": counts})
