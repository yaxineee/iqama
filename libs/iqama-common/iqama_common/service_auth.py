"""Service-to-service authentication (no dependency on django.contrib.auth).

Internal calls carry a short-lived JWT signed with SERVICE_JWT_KEY, a key that
is different from the user-token key.
"""
import time

import jwt
from django.conf import settings
from rest_framework import authentication, exceptions

from .conf import DEV_SERVICE_KEY, env

# ---------------------------------------------------------------- service JWTs
SERVICE_TOKEN_TTL = 60


def _service_key():
    return getattr(settings, "SERVICE_JWT_KEY", None) or env("SERVICE_JWT_KEY", DEV_SERVICE_KEY)


def mint_service_token(issuer=None, audience="iqama-internal"):
    issuer = issuer or getattr(settings, "SERVICE_NAME", "unknown")
    now = int(time.time())
    payload = {"iss": issuer, "aud": audience, "iat": now, "exp": now + SERVICE_TOKEN_TTL, "typ": "service"}
    return jwt.encode(payload, _service_key(), algorithm="HS256")


class ServicePrincipal:
    is_authenticated = True
    is_anonymous = False
    is_admin = False
    role = "SERVICE"
    id = None
    pk = None

    def __init__(self, name):
        self.service_name = name

    def __str__(self):
        return f"service:{self.service_name}"


class ServiceTokenAuthentication(authentication.BaseAuthentication):
    """Authenticates internal calls (header: Authorization: Service <jwt>)."""

    keyword = "Service"

    def authenticate(self, request):
        header = request.META.get("HTTP_AUTHORIZATION", "")
        parts = header.split()
        if len(parts) != 2 or parts[0] != self.keyword:
            return None
        try:
            payload = jwt.decode(parts[1], _service_key(), algorithms=["HS256"], audience="iqama-internal")
        except jwt.PyJWTError as exc:
            raise exceptions.AuthenticationFailed("Invalid service token.") from exc
        if payload.get("typ") != "service":
            raise exceptions.AuthenticationFailed("Invalid service token.")
        return ServicePrincipal(payload.get("iss", "unknown")), payload

    def authenticate_header(self, request):
        return self.keyword
