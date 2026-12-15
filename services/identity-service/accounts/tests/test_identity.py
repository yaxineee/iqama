from unittest import mock

from django.contrib.auth.models import Group
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from accounts.models import Role, User
from iqama_common.exceptions import ServiceUnavailable
from iqama_common.testing import service_header

PASSWORD = "Str0ng-Passw0rd!"


def make_user(email="sami@iqama.test", role=Role.STUDENT, **extra):
    defaults = {"first_name": "Sami", "last_name": "Test"}
    if role == Role.STUDENT:
        defaults["student_number"] = extra.pop("student_number", email.split("@")[0])
    return User.objects.create_user(email=email, password=PASSWORD, role=role, **defaults, **extra)


class FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self._payload = payload or {"deleted": 0}

    def json(self):
        return self._payload


class ModelTests(APITestCase):
    def test_password_is_hashed_and_role_group_assigned(self):
        user = make_user()
        self.assertNotEqual(user.password, PASSWORD)
        self.assertTrue(user.check_password(PASSWORD))
        self.assertTrue(user.groups.filter(name="STUDENT").exists())

    def test_role_groups_created(self):
        self.assertEqual(set(Group.objects.values_list("name", flat=True)) >= {"STUDENT", "ADMIN", "EMPLOYER"}, True)


class RegistrationTests(APITestCase):
    url = "/api/v1/auth/register/"

    def payload(self, **overrides):
        data = {"email": "New@Iqama.test", "first_name": "Nour", "last_name": "B", "student_number": "2026123",
                "residence": "Résidence A", "room": "A-1", "password": PASSWORD, "password_confirm": PASSWORD}
        data.update(overrides)
        return data

    def test_register_creates_student_even_if_role_sent(self):
        res = self.client.post(self.url, self.payload(role="ADMIN"))
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["role"], "STUDENT")
        self.assertEqual(res.data["email"], "new@iqama.test")
        self.assertNotIn("password", res.data)

    def test_duplicate_email_refused(self):
        make_user("new@iqama.test")
        res = self.client.post(self.url, self.payload())
        self.assertEqual(res.status_code, 400)
        self.assertIn("email", res.data["error"]["details"])

    def test_weak_password_and_mismatch(self):
        self.assertEqual(self.client.post(self.url, self.payload(password="123", password_confirm="123")).status_code, 400)
        res = self.client.post(self.url, self.payload(password_confirm="Other-Passw0rd!"))
        self.assertIn("password_confirm", res.data["error"]["details"])

    def test_employer_registration(self):
        res = self.client.post("/api/v1/auth/register/employer/", {
            "email": "shop@iqama.test", "first_name": "K", "last_name": "H", "company_name": "Café",
            "password": PASSWORD, "password_confirm": PASSWORD})
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["role"], "EMPLOYER")


class LoginTests(APITestCase):
    def setUp(self):
        self.user = make_user()

    def login(self, email="sami@iqama.test", password=PASSWORD):
        return self.client.post("/api/v1/auth/login/", {"email": email, "password": password})

    def test_login_returns_tokens_with_identity_claims(self):
        res = self.login("SAMI@iqama.test")
        self.assertEqual(res.status_code, 200)
        claims = AccessToken(res.data["access"])
        self.assertEqual(claims["role"], "STUDENT")
        self.assertEqual(str(claims["user_id"]), str(self.user.pk))
        self.assertEqual(claims["name"], "Sami Test")
        self.assertEqual(res.data["user"]["email"], "sami@iqama.test")

    def test_wrong_credentials_generic_message(self):
        res = self.login(password="wrong")
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.data["error"]["message"], "Incorrect email or password.")
        self.assertEqual(self.login("nobody@iqama.test").data["error"]["message"], "Incorrect email or password.")

    def test_suspended_account_refused(self):
        self.user.is_active = False
        self.user.save()
        res = self.login()
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.data["error"]["code"], "account_suspended")

    def test_logout_blacklists_refresh(self):
        refresh = self.login().data["refresh"]
        self.assertEqual(self.client.post("/api/v1/auth/logout/", {"refresh": refresh}).status_code, 204)
        self.assertEqual(self.client.post("/api/v1/auth/refresh/", {"refresh": refresh}).status_code, 401)

    def test_refresh_refused_after_suspension(self):
        refresh = self.login().data["refresh"]
        self.assertEqual(self.client.post("/api/v1/auth/refresh/", {"refresh": refresh}).status_code, 200)
        User.objects.filter(pk=self.user.pk).update(is_active=False)
        refresh2 = RefreshTokenHelper.fresh(self.user)
        self.assertEqual(self.client.post("/api/v1/auth/refresh/", {"refresh": refresh2}).status_code, 401)


class RefreshTokenHelper:
    @staticmethod
    def fresh(user):
        from rest_framework_simplejwt.tokens import RefreshToken
        return str(RefreshToken.for_user(user))


class ProfileTests(APITestCase):
    def setUp(self):
        self.user = make_user()
        token = self.client.post("/api/v1/auth/login/", {"email": self.user.email, "password": PASSWORD}).data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def test_me_requires_auth(self):
        self.client.credentials()
        self.assertEqual(self.client.get("/api/v1/users/me/").status_code, 401)

    def test_cannot_change_own_role(self):
        res = self.client.patch("/api/v1/users/me/", {"role": "ADMIN", "room": "Z-9"})
        self.assertEqual(res.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.role, "STUDENT")
        self.assertEqual(self.user.room, "Z-9")

    def test_change_password_requires_current(self):
        url = "/api/v1/users/me/password/"
        bad = self.client.post(url, {"current_password": "x", "new_password": "N3w-Passw0rd!", "new_password_confirm": "N3w-Passw0rd!"})
        self.assertEqual(bad.status_code, 400)
        ok = self.client.post(url, {"current_password": PASSWORD, "new_password": "N3w-Passw0rd!", "new_password_confirm": "N3w-Passw0rd!"})
        self.assertEqual(ok.status_code, 204)

    def test_student_cannot_access_admin_users(self):
        self.assertEqual(self.client.get("/api/v1/users/").status_code, 403)


class AdminTests(APITestCase):
    def setUp(self):
        self.admin = make_user("admin@iqama.test", Role.ADMIN)
        self.student = make_user()
        token = self.client.post("/api/v1/auth/login/", {"email": self.admin.email, "password": PASSWORD}).data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def test_list_search_filter(self):
        res = self.client.get("/api/v1/users/?role=STUDENT&search=sami")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["count"], 1)

    def test_suspend_and_reactivate(self):
        self.assertFalse(self.client.post(f"/api/v1/users/{self.student.pk}/suspend/").data["is_active"])
        self.assertTrue(self.client.post(f"/api/v1/users/{self.student.pk}/reactivate/").data["is_active"])

    def test_cannot_suspend_self(self):
        self.assertEqual(self.client.post(f"/api/v1/users/{self.admin.pk}/suspend/").status_code, 409)

    def test_create_admin(self):
        res = self.client.post("/api/v1/users/", {"email": "a2@iqama.test", "first_name": "A", "last_name": "B",
                                                  "role": "ADMIN", "password": PASSWORD, "password_confirm": PASSWORD})
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["role"], "ADMIN")

    @mock.patch("accounts.views.call_service", return_value=FakeResponse())
    def test_delete_purges_every_service(self, call):
        res = self.client.delete(f"/api/v1/users/{self.student.pk}/")
        self.assertEqual(res.status_code, 200)
        self.assertFalse(User.objects.filter(pk=self.student.pk).exists())
        called = {c.args[0] for c in call.call_args_list}
        self.assertEqual(called, {"marketplace", "jobs", "lost-found", "mental-health", "residence", "events"})

    @mock.patch("accounts.views.call_service")
    def test_delete_with_unavailable_service_suspends(self, call):
        def side_effect(service, *args, **kwargs):
            if service == "events":
                raise ServiceUnavailable("down")
            return FakeResponse()
        call.side_effect = side_effect
        res = self.client.delete(f"/api/v1/users/{self.student.pk}/")
        self.assertEqual(res.status_code, 503)
        self.assertEqual(res.data["error"]["details"]["failed_services"], ["events"])
        self.student.refresh_from_db()
        self.assertFalse(self.student.is_active)


class InternalApiTests(APITestCase):
    def test_lookup_requires_service_token(self):
        user = make_user()
        self.assertEqual(self.client.get(f"/internal/v1/users/lookup/?email={user.email}").status_code, 401)
        res = self.client.get(f"/internal/v1/users/lookup/?email={user.email.upper()}", **service_header())
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["id"], user.pk)

    def test_user_token_rejected_on_internal(self):
        user = make_user()
        token = str(AccessToken.for_user(user))
        res = self.client.get("/internal/v1/stats/", HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertIn(res.status_code, (401, 403))

    def test_stats(self):
        make_user()
        res = self.client.get("/internal/v1/stats/", **service_header())
        self.assertEqual(res.data["users"]["students"], 1)
