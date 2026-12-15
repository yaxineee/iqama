"""drf-spectacular integration: document the JWT security scheme and keep
internal (service-to-service) endpoints out of the public API docs."""
from drf_spectacular.extensions import OpenApiAuthenticationExtension


class StatelessJWTScheme(OpenApiAuthenticationExtension):
    target_class = "iqama_common.auth.StatelessJWTAuthentication"
    name = "jwtAuth"

    def get_security_definition(self, auto_schema):
        return {"type": "http", "scheme": "bearer", "bearerFormat": "JWT",
                "description": "Access token from POST /api/v1/auth/login/ (Identity service)."}


class ServiceTokenScheme(OpenApiAuthenticationExtension):
    target_class = "iqama_common.service_auth.ServiceTokenAuthentication"
    name = "serviceAuth"

    def get_security_definition(self, auto_schema):
        return {"type": "apiKey", "in": "header", "name": "Authorization",
                "description": "Internal only: 'Service <jwt>' signed with SERVICE_JWT_KEY."}


def exclude_internal(endpoints, **kwargs):
    return [e for e in endpoints if not e[0].startswith("/internal/") and not e[0].startswith("/health/")]
