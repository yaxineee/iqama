from unittest import mock

from rest_framework.test import APITestCase

from iqama_common.exceptions import ServiceUnavailable
from iqama_common.testing import RoleClientMixin
from wellbeing.models import PeerSupporter, ResourceCategory, SupportRequest

API = "/api/v1/wellbeing"


class FakeResponse:
    def __init__(self, status_code, payload=None):
        self.status_code, self._payload = status_code, payload or {}

    def json(self):
        return self._payload


class ResourceTests(RoleClientMixin, APITestCase):
    def setUp(self):
        self.cat = ResourceCategory.objects.get(slug="stress")

    def create(self, **overrides):
        self.as_admin()
        data = {"title": "Breathing exercise", "summary": "4-7-8", "content": "Inhale…", "resource_type": "EXERCISE",
                "category": self.cat.pk}
        data.update(overrides)
        return self.client.post(f"{API}/resources/", data)

    def test_only_admin_manages(self):
        self.as_student()
        self.assertEqual(self.client.post(f"{API}/resources/", {"title": "x"}).status_code, 403)

    def test_published_only_visible_with_disclaimer(self):
        rid = self.create().data["id"]
        self.as_student()
        self.assertEqual(self.client.get(f"{API}/resources/").data["count"], 0)
        self.assertEqual(self.client.get(f"{API}/categories/").data, [])  # empty categories hidden
        self.as_admin()
        self.client.post(f"{API}/resources/{rid}/publish/")
        self.as_student()
        res = self.client.get(f"{API}/resources/{rid}/")
        self.assertEqual(res.status_code, 200)
        self.assertIn("do not replace", res.data["disclaimer"])
        cats = self.client.get(f"{API}/categories/").data
        self.assertEqual([c["slug"] for c in cats], ["stress"])
        self.assertEqual(cats[0]["resource_count"], 1)

    def test_publish_requires_content_or_link(self):
        rid = self.create(content="", url="").data["id"]
        res = self.client.post(f"{API}/resources/{rid}/publish/")
        self.assertEqual(res.status_code, 400)
        self.assertIn("content", res.data["error"]["details"])


class SupportTests(RoleClientMixin, APITestCase):
    def setUp(self):
        self.supporter = PeerSupporter.objects.create(user_id=20, display_name="Nadia", topics="STRESS")

    def create_request(self, user_id=1, **extra):
        self.as_student(user_id, name="Sami Test")
        data = {"topic": "STRESS", "message": "Exams are overwhelming", "is_anonymous": True}
        data.update(extra)
        res = self.client.post(f"{API}/support-requests/", data)
        self.assertEqual(res.status_code, 201, res.data)
        return res.data

    def test_admin_cannot_read_confidential_content(self):
        req = self.create_request()
        self.as_admin()
        self.assertEqual(self.client.get(f"{API}/support-requests/").data["count"], 0)
        self.assertEqual(self.client.get(f"{API}/support-requests/{req['id']}/").status_code, 404)
        overview = self.client.get(f"{API}/support-requests/overview/").data
        self.assertEqual(overview["by_status"], {"OPEN": 1})
        self.assertNotIn("message", str(overview))

    def test_other_students_cannot_see_request(self):
        req = self.create_request(1)
        self.as_student(2)
        self.assertEqual(self.client.get(f"{API}/support-requests/").data["count"], 0)
        self.assertEqual(self.client.get(f"{API}/support-requests/{req['id']}/").status_code, 404)
        self.assertEqual(self.client.get(f"{API}/support-requests/{req['id']}/messages/").status_code, 404)

    def test_supporter_queue_is_anonymised_then_claim_and_converse(self):
        req = self.create_request(1)
        self.as_student(20)
        queue = self.client.get(f"{API}/support-requests/?scope=queue").data["results"]
        self.assertEqual(len(queue), 1)
        self.assertIsNone(queue[0]["student_name"])
        self.assertEqual(self.client.get(f"{API}/support-requests/{req['id']}/messages/").status_code, 403)
        self.assertEqual(self.client.post(f"{API}/support-requests/{req['id']}/claim/").data["status"], "ASSIGNED")
        self.assertEqual(self.client.post(f"{API}/support-requests/{req['id']}/messages/", {"body": "Hi, I'm here"}).status_code, 201)

        self.as_student(1)
        msgs = self.client.get(f"{API}/support-requests/{req['id']}/messages/").data
        self.assertEqual(msgs[0]["author_role"], "SUPPORTER")
        self.assertFalse(msgs[0]["is_mine"])
        self.assertEqual(self.client.post(f"{API}/support-requests/{req['id']}/close/").data["status"], "CLOSED")
        self.assertEqual(self.client.post(f"{API}/support-requests/{req['id']}/messages/", {"body": "x"}).status_code, 409)

    def test_non_anonymous_name_visible_to_supporter(self):
        req = self.create_request(1, is_anonymous=False)
        self.as_student(20)
        self.client.post(f"{API}/support-requests/{req['id']}/claim/")
        self.assertEqual(self.client.get(f"{API}/support-requests/{req['id']}/").data["student_name"], "Sami Test")

    def test_second_supporter_cannot_take_assigned_request(self):
        PeerSupporter.objects.create(user_id=21, display_name="Omar")
        req = self.create_request(1, preferred_supporter=self.supporter.pk)
        self.assertEqual(req["status"], "ASSIGNED")
        self.as_student(21)
        self.assertEqual(self.client.get(f"{API}/support-requests/{req['id']}/").status_code, 404)

    def test_non_supporter_cannot_claim(self):
        req = self.create_request(1)
        self.as_student(3)
        self.assertEqual(self.client.post(f"{API}/support-requests/{req['id']}/claim/").status_code, 404)

    def test_supporter_me(self):
        self.as_student(20)
        self.assertTrue(self.client.get(f"{API}/supporters/me/").data["is_supporter"])
        self.as_student(3)
        self.assertFalse(self.client.get(f"{API}/supporters/me/").data["is_supporter"])


class AppointSupporterTests(RoleClientMixin, APITestCase):
    """Cross-service workflow: Mental-health asks Identity (through discovery) who owns an email."""

    @mock.patch("wellbeing.views.call_service")
    def test_admin_appoints_student_by_email(self, call):
        call.return_value = FakeResponse(200, {"id": 7, "full_name": "Lina B", "role": "STUDENT", "is_active": True})
        self.as_admin()
        res = self.client.post(f"{API}/supporters/", {"email": "lina@iqama.test", "bio": "Listener", "topics": "stress, sleep"})
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["user_id"], 7)
        self.assertEqual(res.data["topics"], "STRESS,SLEEP")
        call.assert_called_once_with("identity", "GET", "/internal/v1/users/lookup/", params={"email": "lina@iqama.test"})

    @mock.patch("wellbeing.views.call_service", return_value=FakeResponse(404))
    def test_unknown_email(self, call):
        self.as_admin()
        res = self.client.post(f"{API}/supporters/", {"email": "nobody@iqama.test"})
        self.assertEqual(res.status_code, 400)

    @mock.patch("wellbeing.views.call_service", side_effect=ServiceUnavailable("down"))
    def test_identity_down_returns_503(self, call):
        self.as_admin()
        res = self.client.post(f"{API}/supporters/", {"email": "x@iqama.test"})
        self.assertEqual(res.status_code, 503)
        self.assertEqual(res.data["error"]["code"], "service_unavailable")

    def test_students_cannot_appoint(self):
        self.as_student()
        self.assertEqual(self.client.post(f"{API}/supporters/", {"email": "x@iqama.test"}).status_code, 403)


class InternalTests(RoleClientMixin, APITestCase):
    def test_purge_student_and_supporter(self):
        sup = PeerSupporter.objects.create(user_id=20, display_name="Nadia")
        SupportRequest.objects.create(student_id=1, student_name="A", topic="STRESS", message="m")
        SupportRequest.objects.create(student_id=2, student_name="B", topic="SLEEP", message="m",
                                      supporter=sup, status="ASSIGNED")
        self.as_service()
        self.assertEqual(self.client.delete("/internal/v1/users/1/data/").data["deleted_support_requests"], 1)
        self.assertTrue(self.client.delete("/internal/v1/users/20/data/").data["removed_supporter_profile"])
        self.assertEqual(SupportRequest.objects.get().status, "OPEN")
