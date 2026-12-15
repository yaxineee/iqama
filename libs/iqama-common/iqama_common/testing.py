"""Test helpers: mint tokens exactly like the Identity service does, without calling it."""
from rest_framework_simplejwt.tokens import AccessToken

from .service_auth import mint_service_token


def make_token(user_id, role="STUDENT", email=None, name=None, company=""):
    token = AccessToken()
    token["user_id"] = user_id
    token["role"] = role
    token["email"] = email or f"user{user_id}@iqama.test"
    token["name"] = name or f"User {user_id}"
    if company:
        token["company"] = company
    return str(token)


def auth_header(user_id, role="STUDENT", **kwargs):
    return {"HTTP_AUTHORIZATION": f"Bearer {make_token(user_id, role, **kwargs)}"}


def service_header(issuer="test-suite"):
    return {"HTTP_AUTHORIZATION": f"Service {mint_service_token(issuer)}"}


class RoleClientMixin:
    """Adds self.as_student(), self.as_admin(), self.as_employer() to APITestCase classes."""

    def as_user(self, user_id, role, **kwargs):
        self.client.credentials(**auth_header(user_id, role, **kwargs))

    def as_student(self, user_id=1, **kwargs):
        self.as_user(user_id, "STUDENT", **kwargs)

    def as_admin(self, user_id=99, **kwargs):
        self.as_user(user_id, "ADMIN", **kwargs)

    def as_employer(self, user_id=50, company="Café Central", **kwargs):
        self.as_user(user_id, "EMPLOYER", company=company, **kwargs)

    def as_service(self):
        self.client.credentials(**service_header())

    def anonymous(self):
        self.client.credentials()
