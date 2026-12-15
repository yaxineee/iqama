"""Uniform error envelope used by every service and by the gateway:

    {"error": {"code": "validation_error", "message": "...", "details": {...}}}
"""
import logging

from django.core.exceptions import PermissionDenied, ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger(__name__)


class BusinessRuleError(exceptions.APIException):
    """A request that is well-formed but violates a business rule (409)."""

    status_code = status.HTTP_409_CONFLICT
    default_code = "business_rule"
    default_detail = "This operation is not allowed in the current state."


class ServiceUnavailable(exceptions.APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_code = "service_unavailable"
    default_detail = "A dependent service is temporarily unavailable."


def error_body(code, message, details=None):
    body = {"error": {"code": code, "message": message}}
    if details:
        body["error"]["details"] = details
    return body


def exception_handler(exc, context):
    if isinstance(exc, DjangoValidationError):
        exc = exceptions.ValidationError(getattr(exc, "message_dict", None) or exc.messages)
    elif isinstance(exc, Http404):
        exc = exceptions.NotFound()
    elif isinstance(exc, PermissionDenied):
        exc = exceptions.PermissionDenied()

    response = drf_exception_handler(exc, context)
    if response is None:
        # Unexpected error: log it, never leak internals to the client.
        logger.exception("Unhandled error", exc_info=exc)
        return Response(error_body("server_error", "An unexpected error occurred."), status=500)

    if isinstance(exc, exceptions.ValidationError):
        details = response.data
        if isinstance(details, list):
            details = {"non_field_errors": details}
        message = "Some fields are invalid."
        if isinstance(details, dict) and list(details.keys()) == ["non_field_errors"]:
            message = str(details["non_field_errors"][0])
        response.data = error_body("validation_error", message, details)
    else:
        detail = response.data.get("detail", str(exc)) if isinstance(response.data, dict) else str(exc)
        code = getattr(exc, "default_code", "error")
        if isinstance(getattr(exc, "detail", None), exceptions.ErrorDetail):
            code = exc.detail.code or code
        response.data = error_body(code, str(detail))
    return response
