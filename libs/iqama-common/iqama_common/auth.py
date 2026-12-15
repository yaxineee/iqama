"""Authentication shared by all services.

* User requests carry an access JWT issued by the Identity service. Services
  validate it locally with the shared signing key (stateless), so no service
  reads the Identity database and no service duplicates user management.
* Service-to-service requests carry a short-lived *service* JWT signed with a
  different key (SERVICE_JWT_KEY), so a user token can never call an internal
  endpoint and a service token can never act as a user.
"""
from rest_framework_simplejwt.authentication import JWTStatelessUserAuthentication
from rest_framework_simplejwt.models import TokenUser

from .service_auth import ServicePrincipal, ServiceTokenAuthentication, mint_service_token  # noqa: F401

ROLE_STUDENT = "STUDENT"
ROLE_ADMIN = "ADMIN"
ROLE_EMPLOYER = "EMPLOYER"


class IqamaTokenUser(TokenUser):
    """User object rebuilt from JWT claims (no database lookup)."""

    @property
    def uid(self):
        """Numeric user id (the user_id claim is serialised as a string)."""
        return int(self.id)

    @property
    def role(self):
        return self.token.get("role", "")

    @property
    def email(self):
        return self.token.get("email", "")

    @property
    def full_name(self):
        return self.token.get("name", "")

    @property
    def company_name(self):
        return self.token.get("company", "")

    @property
    def is_admin(self):
        return self.role == ROLE_ADMIN

    @property
    def is_student(self):
        return self.role == ROLE_STUDENT

    @property
    def is_employer(self):
        return self.role == ROLE_EMPLOYER

    @property
    def is_staff(self):
        return self.is_admin


class StatelessJWTAuthentication(JWTStatelessUserAuthentication):
    """Validates the Identity-issued access token on every request."""
