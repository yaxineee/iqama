"""DRF permission classes reused by services (role checks only; ownership rules stay in each service)."""
from rest_framework import permissions

from .auth import ROLE_ADMIN, ROLE_EMPLOYER, ROLE_STUDENT
from .service_auth import ServicePrincipal


def _role(request):
    return getattr(request.user, "role", None)


class IsAdmin(permissions.BasePermission):
    message = "This action is reserved to administrators."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and _role(request) == ROLE_ADMIN)


class IsStudent(permissions.BasePermission):
    message = "This action is reserved to students."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and _role(request) == ROLE_STUDENT)


class IsEmployer(permissions.BasePermission):
    message = "This action is reserved to local businesses."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and _role(request) == ROLE_EMPLOYER)


class IsAdminOrReadOnly(permissions.BasePermission):
    message = "Only administrators can modify this resource."

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        return request.method in permissions.SAFE_METHODS or _role(request) == ROLE_ADMIN


class IsInternalService(permissions.BasePermission):
    message = "Internal endpoint: service credentials required."

    def has_permission(self, request, view):
        return isinstance(request.user, ServicePrincipal)


def has_role(*roles):
    class _HasRole(permissions.BasePermission):
        message = "Your role does not allow this action."

        def has_permission(self, request, view):
            return bool(request.user and request.user.is_authenticated and _role(request) in roles)

    _HasRole.__name__ = "HasRole_" + "_".join(roles)
    return _HasRole
