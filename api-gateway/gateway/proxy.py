"""Reverse proxy: /api/v1/<prefix>/... -> healthy instance of the owning service.

Responsibilities (course: API Gateway = single entry point, routing,
authentication, throttling): route by prefix using service discovery,
round-robin across instances, fail over on connection errors, reject invalid
tokens early, rate-limit login, and translate infrastructure failures into the
platform's uniform error format.
"""
import logging
import threading
import time
import uuid
from collections import defaultdict, deque

import jwt
import requests
from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt

from iqama_common import registry
from iqama_common.exceptions import ServiceUnavailable, error_body

logger = logging.getLogger("iqama.gateway")

HOP_BY_HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailers",
              "transfer-encoding", "upgrade", "host", "content-length", "content-encoding"}
IDEMPOTENT = {"GET", "HEAD", "OPTIONS", "PUT", "DELETE"}

_login_attempts = defaultdict(deque)
_login_lock = threading.Lock()


def _error(status, code, message):
    return JsonResponse(error_body(code, message), status=status)


def _client_ip(request):
    return request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip() or request.META.get("REMOTE_ADDR", "")


def _rate_limited(request):
    now = time.monotonic()
    with _login_lock:
        attempts = _login_attempts[_client_ip(request)]
        while attempts and now - attempts[0] > 60:
            attempts.popleft()
        if len(attempts) >= settings.LOGIN_RATE_LIMIT:
            return True
        attempts.append(now)
    return False


def _check_token(request):
    """Early rejection of forged/expired user tokens. Services re-validate (defence in depth)."""
    header = request.META.get("HTTP_AUTHORIZATION", "")
    if not header:
        return None
    parts = header.split()
    if len(parts) != 2 or parts[0] != "Bearer":
        return _error(401, "not_authenticated", "Malformed Authorization header.")
    try:
        jwt.decode(parts[1], settings.SIMPLE_JWT["SIGNING_KEY"], algorithms=[settings.SIMPLE_JWT["ALGORITHM"]])
    except jwt.ExpiredSignatureError:
        return _error(401, "token_not_valid", "Your session has expired.")
    except jwt.PyJWTError:
        return _error(401, "token_not_valid", "Invalid authentication token.")
    return None


def _forward_headers(request, request_id):
    headers = {}
    for key, value in request.headers.items():
        if key.lower() not in HOP_BY_HOP:
            headers[key] = value
    headers["X-Request-ID"] = request_id
    headers["X-Forwarded-For"] = _client_ip(request)
    headers["X-Forwarded-Host"] = request.get_host()
    headers["X-Forwarded-Proto"] = request.scheme
    return headers


@csrf_exempt  # authentication uses Bearer tokens in a header, never cookies
def proxy(request, prefix, rest=""):
    service = settings.GATEWAY_ROUTES.get(prefix)
    if not service:
        return _error(404, "not_found", "Unknown API route.")
    if prefix == "auth" and rest.startswith("login") and request.method == "POST" and _rate_limited(request):
        return _error(429, "throttled", "Too many login attempts. Try again in a minute.")
    rejected = _check_token(request)
    if rejected:
        return rejected

    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
    path = request.get_full_path()  # services expose the same public paths
    try:
        instances = registry.ordered_instances(service)
    except ServiceUnavailable:
        return _error(503, "service_unavailable", f"The {service} service is temporarily unavailable.")

    body = request.body
    headers = _forward_headers(request, request_id)
    for attempt, instance in enumerate(instances):
        url = instance["base_url"].rstrip("/") + path
        started = time.monotonic()
        try:
            upstream = requests.request(request.method, url, headers=headers, data=body,
                                        timeout=settings.GATEWAY_TIMEOUT, allow_redirects=False)
        except requests.ConnectionError:
            # Nothing reached the service: safe to try the next instance for any method.
            logger.warning("%s %s -> %s unreachable, failing over", request.method, path, instance["instance_id"])
            registry.invalidate(service)
            continue
        except requests.Timeout:
            logger.error("%s %s -> %s timed out", request.method, path, instance["instance_id"])
            if request.method in IDEMPOTENT and attempt + 1 < len(instances):
                continue
            return _error(504, "gateway_timeout", f"The {service} service did not answer in time.")
        logger.info("%s %s -> %s %s (%.0f ms) [%s]", request.method, path, instance["instance_id"],
                    upstream.status_code, (time.monotonic() - started) * 1000, request_id)
        response = HttpResponse(upstream.content, status=upstream.status_code,
                                content_type=upstream.headers.get("Content-Type", "application/json"))
        for key, value in upstream.headers.items():
            if key.lower() not in HOP_BY_HOP and key.lower() != "content-type":
                response[key] = value
        response["X-Request-ID"] = request_id
        response["X-Served-By"] = instance["instance_id"]
        return response
    return _error(503, "service_unavailable", f"The {service} service is temporarily unavailable.")
