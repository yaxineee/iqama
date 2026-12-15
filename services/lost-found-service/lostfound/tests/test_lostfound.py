from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from iqama_common.testing import RoleClientMixin
from lostfound.models import LostFoundReport

URL = "/api/v1/lost-found/reports/"


class Base(RoleClientMixin, APITestCase):
    def data(self, **overrides):
        d = {"report_type": "FOUND", "title": "Blue backpack", "description": "Found near block C",
             "category": "BAGS", "event_date": str(timezone.localdate()), "place": "Block C", "contact_info": "0550"}
        d.update(overrides)
        return d

    def create(self, user_id=1, **overrides):
        self.as_student(user_id)
        res = self.client.post(URL, self.data(**overrides))
        self.assertEqual(res.status_code, 201, res.data)
        return res.data


class PublishTests(Base):
    def test_minimum_fields(self):
        self.as_student()
        res = self.client.post(URL, {})
        self.assertEqual(res.status_code, 400)
        for f in ("title", "description", "category", "event_date", "report_type"):
            self.assertIn(f, res.data["error"]["details"])

    def test_future_date_refused(self):
        self.as_student()
        future = str(timezone.localdate() + timedelta(days=1))
        self.assertEqual(self.client.post(URL, self.data(event_date=future)).status_code, 400)

    def test_author_from_token(self):
        report = self.create(4)
        self.assertEqual(report["author_id"], 4)
        self.assertEqual(report["status"], "OPEN")

    def test_requires_login(self):
        self.assertEqual(self.client.get(URL).status_code, 401)


class ManageTests(Base):
    def setUp(self):
        self.report = self.create(1)
        self.detail = f"{URL}{self.report['id']}/"

    def test_other_student_forbidden(self):
        self.as_student(2)
        self.assertEqual(self.client.patch(self.detail, {"title": "x"}).status_code, 403)
        self.assertEqual(self.client.post(f"{self.detail}resolve/").status_code, 403)
        self.assertEqual(self.client.delete(self.detail).status_code, 403)

    def test_resolve_removes_from_main_list(self):
        self.as_student(1)
        self.assertEqual(self.client.post(f"{self.detail}resolve/").data["status"], "RESOLVED")
        self.as_student(2)
        self.assertEqual(self.client.get(URL).data["count"], 0)
        self.as_student(1)
        self.assertEqual(self.client.get(URL).data["count"], 0)
        self.assertEqual(self.client.get(f"{URL}?mine=true").data["count"], 1)

    def test_filters(self):
        self.create(3, report_type="LOST", category="KEYS", title="Keys")
        self.as_student(2)
        self.assertEqual(self.client.get(f"{URL}?report_type=LOST").data["count"], 1)
        self.assertEqual(self.client.get(f"{URL}?category=BAGS").data["count"], 1)
        self.assertEqual(self.client.get(f"{URL}?search=keys").data["count"], 1)

    def test_admin_hide_restore(self):
        self.as_admin()
        self.assertEqual(self.client.post(f"{self.detail}hide/", {"reason": "Spam"}).data["status"], "HIDDEN")
        self.as_student(2)
        self.assertEqual(self.client.get(self.detail).status_code, 404)
        self.as_admin()
        self.assertEqual(self.client.post(f"{self.detail}restore/").data["status"], "OPEN")


class ClaimTests(Base):
    def setUp(self):
        self.report = self.create(1)
        self.detail = f"{URL}{self.report['id']}/"

    def test_claim_workflow_and_privacy(self):
        self.as_student(2, name="Lina")
        res = self.client.post(f"{self.detail}claim/", {"claimant_contact": "0661", "message": "It has my name tag"})
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(self.client.post(f"{self.detail}claim/", {"claimant_contact": "x", "message": "y"}).status_code, 409)
        self.assertEqual(self.client.get(f"{self.detail}claims/").status_code, 403)

        self.as_student(3)
        self.assertEqual(self.client.get("/api/v1/lost-found/claims/").data["count"], 0)

        self.as_student(1)
        self.assertEqual(self.client.get(self.detail).data["pending_claims"], 1)
        claim_id = self.client.get(f"{self.detail}claims/").data[0]["id"]
        self.assertEqual(self.client.post(f"/api/v1/lost-found/claims/{claim_id}/accept/").data["status"], "ACCEPTED")

        self.as_student(2)
        self.assertEqual(self.client.get(self.detail).data["my_claim_status"], "ACCEPTED")
        self.assertEqual(self.client.post(f"/api/v1/lost-found/claims/{claim_id}/decline/").status_code, 403)

    def test_cannot_claim_own_report(self):
        self.as_student(1)
        self.assertEqual(self.client.post(f"{self.detail}claim/", {"claimant_contact": "x", "message": "y"}).status_code, 409)

    def test_purge(self):
        self.as_student(2)
        self.client.post(f"{self.detail}claim/", {"claimant_contact": "x", "message": "y"})
        self.as_service()
        self.assertEqual(self.client.delete("/internal/v1/users/2/data/").data["deleted_claims"], 1)
        self.assertEqual(self.client.delete("/internal/v1/users/1/data/").data["deleted_reports"], 1)
        self.assertFalse(LostFoundReport.objects.exists())
